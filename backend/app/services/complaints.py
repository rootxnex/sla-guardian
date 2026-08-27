from __future__ import annotations

from copy import deepcopy
from datetime import timedelta

from ..core.errors import ConflictError, NotFoundError
from ..engine import utcnow
from ..adapters.decisions import decision_adapter
from ..models import (ComplaintCreate, ComplaintRelationship, EscalationRecord,
                      Event, Incident, SLACycle, Status)
from ..repositories.complaints import ComplaintRepository
from ..schemas.complaints import ComplaintCreateRequest, ComplaintFilters, ComplaintUpdateRequest, SimulationRequestV1
from ..store import Store
from .intelligence import duplicate_score, semantic_similarity

TERMINAL = {Status.RESOLVED, Status.CLOSED}
TRANSITIONS = {
    Status.ASSIGNED: {Status.IN_PROGRESS},
    Status.IN_PROGRESS: {Status.RESOLVED},
    Status.RESOLVED: {Status.CLOSED, Status.REOPENED},
    Status.CLOSED: {Status.REOPENED},
    Status.REOPENED: {Status.IN_PROGRESS},
}
ESCALATION_RANK = {"NORMAL": 0, "WATCH": 1, "L1": 2, "L2": 3, "L3": 4}


class ComplaintService:
    def __init__(self, repository: ComplaintRepository, store: Store) -> None:
        self.repository, self.store = repository, store

    def require(self, complaint_id: str):
        complaint = self.repository.get(complaint_id)
        if not complaint:
            raise NotFoundError("Complaint not found")
        return complaint

    def enrichment(self, complaint_id: str) -> dict:
        """Return non-authoritative local NLP evidence for operator review."""
        complaint = self.require(complaint_id)
        result = self.store.analyzer.enrich(complaint.description)
        return {
            "complaint_id": complaint.complaint_id,
            "category": result.category,
            "category_confidence": result.confidence,
            "urgency_signal": result.urgency,
            "language": result.language,
            "references": list(result.references),
            "matched_keywords": list(result.matched_keywords),
            "summary": result.summary,
            "model": result.model,
            "advisory_only": True,
            "decision_engine_note": "Priority and escalation are calculated separately by deterministic rules.",
        }

    def serialize(self, complaint) -> dict:
        state = self.store.refresh(complaint)
        data = complaint.model_dump(mode="json")
        data["escalation_score"] = state["escalation_score"]
        data["escalation_level"] = state["escalation_level"]
        data["escalation_reasons"] = state["escalation_reasons"]
        data["sla"] = {"duration_minutes": complaint.sla_duration_minutes, "started_at": complaint.sla_started_at,
            "deadline": state["deadline"], "consumed_percent": state["consumed_percent"],
            "consumed_percentage": state["consumed_percent"],
            "remaining_minutes": state["remaining_minutes"], "policy_version": complaint.sla_policy_version,
            "cycle": complaint.sla_cycle, "breached": state["consumed_percent"] > 100}
        data["priority"] = {"score": complaint.priority_score, "level": complaint.priority_level,
            "reasons": complaint.priority_reasons, "rule_version": "priority-1.0"}
        data["escalation"] = {"risk_score": state["escalation_score"], "score": state["escalation_score"],
            "level": state["escalation_level"], "reasons": state["escalation_reasons"],
            "rule_version": "escalation-1.0", "active_level": complaint.escalation_level}
        department = self.repository.department(complaint.department_id)
        data["department"] = department.model_dump() if department else None
        data["sla_cycles"] = [cycle.model_dump(mode="json") for cycle in self.store.sla_cycles.get(complaint.complaint_id, [])]
        data["relationships"] = [relationship.model_dump(mode="json") for relationship in self.store.relationships
            if complaint.complaint_id in {relationship.complaint_id, relationship.related_complaint_id}]
        return data

    def create(self, request: ComplaintCreateRequest) -> dict:
        complaint = self.store.create(ComplaintCreate(customer_id=request.customer_id, description=request.description,
            category=request.category, severity=request.severity, customer_impact=request.customer_impact))
        with self.store.lock:
            stored = self.store.complaints[complaint.complaint_id]
            stored.title = request.title or request.description[:80]
            stored.location = request.location
            if request.sla_duration_minutes:
                old_duration, old_deadline = stored.sla_duration_minutes, stored.sla_deadline
                stored.sla_duration_minutes = request.sla_duration_minutes
                stored.sla_deadline = stored.sla_started_at + timedelta(minutes=request.sla_duration_minutes)
                cycle = self.store.sla_cycles[stored.complaint_id][-1]
                cycle.duration_minutes, cycle.deadline = request.sla_duration_minutes, stored.sla_deadline
                stored.events.append(Event(event_type="SLA_CHANGED", payload={"old_duration_minutes": old_duration,
                    "new_duration_minutes": request.sla_duration_minutes, "old_deadline": old_deadline.isoformat(),
                    "new_deadline": stored.sla_deadline.isoformat(), "policy_version": stored.sla_policy_version}, created_at=utcnow()))
            self._detect_relationships(stored)
            self._recalculate_priority(stored)
            self.evaluate_escalation(stored.complaint_id)
            complaint = self.store.get(stored.complaint_id)
            self.store.persist()
        return self.serialize(complaint)

    def list(self, filters: ComplaintFilters) -> dict:
        complaints, total = self.repository.list(filters)
        return {"items": [self.serialize(item) for item in complaints], "total": total,
                "limit": filters.limit, "offset": filters.offset}

    def update(self, complaint_id: str, request: ComplaintUpdateRequest) -> dict:
        with self.store.lock:
            complaint = self.store.complaints.get(complaint_id)
            if not complaint:
                raise NotFoundError("Complaint not found")
            if request.expected_version and complaint.version != request.expected_version:
                raise ConflictError("Complaint was modified by another request")
            now = utcnow()
            changes = {}
            if request.status and request.status != complaint.status:
                if request.status not in TRANSITIONS.get(complaint.status, set()):
                    raise ConflictError(f"Invalid transition: {complaint.status.value} → {request.status.value}")
                changes["status"] = {"from": complaint.status.value, "to": request.status.value}
                complaint.status = request.status
                if request.status == Status.REOPENED:
                    previous = self.store.sla_cycles[complaint_id][-1]
                    previous.status, previous.completed_at = "COMPLETED", now
                    complaint.reopen_count += 1
                    complaint.sla_cycle += 1
                    complaint.sla_started_at = now
                    complaint.sla_deadline = now + timedelta(minutes=complaint.sla_duration_minutes)
                    complaint.stored_escalation_level = 0
                    self.store.sla_cycles[complaint_id].append(SLACycle(cycle=complaint.sla_cycle,
                        started_at=now, deadline=complaint.sla_deadline, duration_minutes=complaint.sla_duration_minutes,
                        policy_version=complaint.sla_policy_version, status="ACTIVE"))
                elif request.status in TERMINAL:
                    cycle = self.store.sla_cycles[complaint_id][-1]
                    cycle.status, cycle.completed_at = "COMPLETED", now
            for field in ("title", "location", "category"):
                value = getattr(request, field)
                if value is not None and value != getattr(complaint, field):
                    changes[field] = {"from": str(getattr(complaint, field)), "to": str(value)}
                    setattr(complaint, field, value)
            if request.department_id and request.department_id != complaint.department_id:
                if not self.repository.department(request.department_id):
                    raise NotFoundError("Department not found")
                changes["department_id"] = {"from": complaint.department_id, "to": request.department_id}
                complaint.department_id = request.department_id
                complaint.reassignment_count += 1
            if request.sla_duration_minutes and request.sla_duration_minutes != complaint.sla_duration_minutes:
                old, old_deadline, old_version = complaint.sla_duration_minutes, complaint.sla_deadline, complaint.sla_policy_version
                complaint.sla_duration_minutes = request.sla_duration_minutes
                complaint.sla_deadline = complaint.sla_started_at + timedelta(minutes=request.sla_duration_minutes)
                complaint.sla_policy_version += 1
                changes["sla_duration_minutes"] = {"from": old, "to": request.sla_duration_minutes}
                changes["sla_deadline"] = {"from": old_deadline.isoformat(), "to": complaint.sla_deadline.isoformat()}
                changes["sla_policy_version"] = {"from": old_version, "to": complaint.sla_policy_version}
                cycle = self.store.sla_cycles[complaint_id][-1]
                cycle.duration_minutes, cycle.deadline, cycle.policy_version = complaint.sla_duration_minutes, complaint.sla_deadline, complaint.sla_policy_version
            complaint.updated_at, complaint.version = now, complaint.version + 1
            complaint.events.append(Event(event_type="COMPLAINT_UPDATED", payload={"changes": changes, "reason": request.reason}, created_at=now))
            self.evaluate_escalation(complaint_id)
            self.store.persist()
        return self.serialize(self.require(complaint_id))

    def priority_queue(self, limit: int = 50) -> list[dict]:
        items, _ = self.repository.list(ComplaintFilters(limit=200))
        unresolved = [item for item in items if item.status not in TERMINAL]
        return [self.serialize(item) for item in sorted(unresolved, key=lambda item: (-item.priority_score, item.created_at))[:limit]]

    def escalation_queue(self, limit: int = 50) -> list[dict]:
        items, _ = self.repository.list(ComplaintFilters(limit=200))
        unresolved = [item for item in items if item.status not in TERMINAL]
        return sorted((self.serialize(item) for item in unresolved), key=lambda item: (-item["escalation"]["score"], item["created_at"]))[:limit]

    def dashboard(self) -> dict:
        priority, escalation = self.priority_queue(), self.escalation_queue()
        return {"stats": {"open": len(priority), "critical": sum(item["priority"]["level"] == "CRITICAL" for item in priority),
                "sla_at_risk": sum(item["escalation"]["score"] >= 60 for item in escalation),
                "breached": sum(item["sla"]["breached"] for item in escalation)},
                "priority_queue": priority, "escalation_queue": escalation,
                "incidents": self.incidents()}

    def simulate(self, request: SimulationRequestV1) -> dict:
        complaint = self.require(request.complaint_id)
        current = self.store.refresh(complaint)
        simulated = deepcopy(complaint)
        now = utcnow() + timedelta(minutes=request.wait_minutes)
        if request.new_sla_duration_minutes:
            simulated.sla_duration_minutes = request.new_sla_duration_minutes
        if request.mark_reopened:
            simulated.reopen_count += 1
        future = self.store.refresh(simulated, now, available=request.department_available, queue=request.queue_load_percent)
        delta = round(future["escalation_score"] - current["escalation_score"], 1)
        action = "ESCALATE_NOW" if future["escalation_level"] != "NORMAL" else "MONITOR"
        return {"complaint_id": complaint.complaint_id, "scenario": request.model_dump(exclude={"complaint_id"}),
                "current": current, "simulated": future, "delta": {"escalation_score": delta},
                "recommendation": {"action": action, "reason": f"Risk changes by {delta} points to {future['escalation_level']}."}}

    def _recalculate_priority(self, complaint) -> None:
        score, level, reasons, _ = decision_adapter.priority(complaint.severity, complaint.customer_impact,
            complaint.urgency_tier, category=complaint.category, incident_signal=complaint.incident_magnitude)
        complaint.priority_score, complaint.priority_level, complaint.priority_reasons = score, level, reasons

    def _detect_relationships(self, complaint) -> None:
        now = utcnow()
        related_cross_customer = []
        for candidate in self.store.complaints.values():
            if candidate.complaint_id == complaint.complaint_id:
                continue
            similarity = semantic_similarity(complaint.description, candidate.description)
            same_customer = complaint.customer_id == candidate.customer_id
            same_category = complaint.category == candidate.category
            score = duplicate_score(similarity, same_customer, same_category)
            relation = "DUPLICATE" if same_customer and same_category and score >= 58 else "RELATED" if same_category and similarity >= .30 else None
            if not relation:
                continue
            if any(r.complaint_id == complaint.complaint_id and r.related_complaint_id == candidate.complaint_id for r in self.store.relationships):
                continue
            self.store.relationships.append(ComplaintRelationship(complaint_id=complaint.complaint_id,
                related_complaint_id=candidate.complaint_id, relationship_type=relation,
                similarity_score=similarity, created_at=now))
            complaint.events.append(Event(event_type="DUPLICATE_LINKED" if relation == "DUPLICATE" else "RELATED_COMPLAINT_LINKED",
                payload={"related_complaint_id": candidate.complaint_id, "similarity_score": similarity}, created_at=now))
            if relation == "DUPLICATE" and not complaint.duplicate_of:
                complaint.duplicate_of = candidate.complaint_id
            if relation == "RELATED" and not same_customer:
                related_cross_customer.append(candidate)
        if len(related_cross_customer) >= 2:
            members = [complaint, *related_cross_customer]
            existing = next((incident for incident in self.store.incidents.values()
                if incident.category == complaint.category and set(incident.complaint_ids) & {m.complaint_id for m in members}), None)
            if not existing:
                incident_id = f"INC-{len(self.store.incidents) + 1:03d}"
                existing = Incident(incident_id=incident_id, title=f"{complaint.category.value.title()} complaint cluster",
                    category=complaint.category, created_at=now, updated_at=now)
                self.store.incidents[incident_id] = existing
            existing.complaint_ids = sorted(set(existing.complaint_ids) | {m.complaint_id for m in members})
            existing.status = "EMERGING" if len(existing.complaint_ids) >= 3 else "POSSIBLE"
            existing.updated_at = now
            magnitude = min(100.0, len(existing.complaint_ids) * 20.0)
            for member in members:
                member.incident_id, member.incident_magnitude = existing.incident_id, magnitude
                self._recalculate_priority(member)

    def evaluate_escalation(self, complaint_id: str) -> EscalationRecord | None:
        complaint = self.store.complaints.get(complaint_id)
        if not complaint or complaint.status in TERMINAL:
            return None
        state = self.store.refresh(complaint)
        calculated = state["escalation_level"]
        cycle_records = [record for (cid, cycle, _), record in self.store.escalation_records.items()
            if cid == complaint_id and cycle == complaint.sla_cycle]
        current_rank = max((ESCALATION_RANK.get(record.level, 0) for record in cycle_records), default=0)
        calculated_rank = ESCALATION_RANK.get(calculated, 0)
        complaint.escalation_score = state["escalation_score"]
        complaint.escalation_reasons = state["escalation_reasons"]
        if calculated_rank <= current_rank or calculated in {"NORMAL", "WATCH"}:
            return None
        key = (complaint_id, complaint.sla_cycle, calculated)
        if key in self.store.escalation_records:
            return None
        now = utcnow()
        record = EscalationRecord(complaint_id=complaint_id, sla_cycle=complaint.sla_cycle,
            level=calculated, score=state["escalation_score"], reasons=state["escalation_reasons"], created_at=now)
        self.store.escalation_records[key] = record
        complaint.escalation_level = calculated
        complaint.events.append(Event(event_type="ESCALATED", payload=record.model_dump(mode="json"), created_at=now))
        self.store.persist()
        return record

    def evaluate_all(self) -> dict:
        created = [record for complaint_id in list(self.store.complaints)
            if (record := self.evaluate_escalation(complaint_id))]
        return {"evaluated": len(self.store.complaints), "new_escalations": len(created),
                "events": [record.model_dump(mode="json") for record in created]}

    def incidents(self) -> list[dict]:
        return [{**incident.model_dump(mode="json"), "related_count": len(incident.complaint_ids)}
            for incident in sorted(self.store.incidents.values(), key=lambda item: len(item.complaint_ids), reverse=True)]

    def relationships(self, complaint_id: str) -> list[dict]:
        self.require(complaint_id)
        return [relationship.model_dump(mode="json") for relationship in self.store.relationships
            if complaint_id in {relationship.complaint_id, relationship.related_complaint_id}]

    def set_department_availability(self, department_id: str, available: bool) -> dict:
        department = self.repository.department(department_id)
        if not department:
            raise NotFoundError("Department not found")
        department.available = available
        rerouted = []
        if not available:
            for complaint in self.store.complaints.values():
                if complaint.department_id != department_id or complaint.status in TERMINAL:
                    continue
                target, reason = self.store.route(complaint.category)
                if target.department_id == department_id:
                    continue
                old = complaint.department_id
                complaint.department_id = target.department_id
                complaint.reassignment_count += 1
                complaint.routing_reason = reason
                complaint.updated_at = utcnow()
                complaint.events.append(Event(event_type="DEPARTMENT_REROUTED", payload={"from": old,
                    "to": target.department_id, "reason": reason}, created_at=complaint.updated_at))
                self.evaluate_escalation(complaint.complaint_id)
                rerouted.append(complaint.complaint_id)
        self.store.persist()
        return {**department.model_dump(), "rerouted_complaints": rerouted}
