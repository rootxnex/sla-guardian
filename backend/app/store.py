from __future__ import annotations

from copy import deepcopy
from datetime import timedelta
from threading import RLock

from .adapters.ai import ComplaintAnalyzer, RuleFallbackAnalyzer
from .adapters.decisions import StandaloneDecisionAdapter, decision_adapter
from .engine import utcnow
from .models import (Category, Complaint, ComplaintCreate, ComplaintRelationship,
                     Department, EscalationRecord, Event, Incident, Level,
                     SLACycle, Status)


DEPARTMENT_BY_CATEGORY = {
    Category.PAYMENT: "DEP-PAY", Category.REFUND: "DEP-FIN", Category.DELIVERY: "DEP-LOG",
    Category.PRODUCT: "DEP-PRO", Category.TECHNICAL: "DEP-TEC", Category.ACCOUNT: "DEP-ACC", Category.OTHER: "DEP-CEN",
}
SLA_MINUTES = {Level.CRITICAL: 120, Level.HIGH: 240, Level.MEDIUM: 480, Level.LOW: 1440}


class Store:
    def __init__(self, analyzer: ComplaintAnalyzer | None = None, decisions: StandaloneDecisionAdapter | None = None, *, seed_data: bool = True) -> None:
        self.lock = RLock()
        self.analyzer = analyzer or RuleFallbackAnalyzer()
        self.decisions = decisions or decision_adapter
        self.departments = {
            "DEP-PAY": Department(department_id="DEP-PAY", name="Payments", capacity=8, active_cases=5, backup_department_id="DEP-FIN"),
            "DEP-FIN": Department(department_id="DEP-FIN", name="Finance Support", capacity=10, active_cases=4, backup_department_id="DEP-CEN"),
            "DEP-LOG": Department(department_id="DEP-LOG", name="Logistics", capacity=12, active_cases=9, backup_department_id="DEP-CEN"),
            "DEP-PRO": Department(department_id="DEP-PRO", name="Product Care", backup_department_id="DEP-CEN"),
            "DEP-TEC": Department(department_id="DEP-TEC", name="Technical Support", backup_department_id="DEP-CEN"),
            "DEP-ACC": Department(department_id="DEP-ACC", name="Account Security", backup_department_id="DEP-CEN"),
            "DEP-CEN": Department(department_id="DEP-CEN", name="Central Queue", capacity=100),
        }
        self.complaints: dict[str, Complaint] = {}
        self.relationships: list[ComplaintRelationship] = []
        self.incidents: dict[str, Incident] = {}
        self.sla_cycles: dict[str, list[SLACycle]] = {}
        self.escalation_records: dict[tuple[str, int, str], EscalationRecord] = {}
        self.next_id = 1040
        self._persist_callback = None
        if seed_data:
            self.seed()

    def set_persistence(self, callback) -> None:
        self._persist_callback = callback

    def persist(self) -> None:
        if self._persist_callback:
            self._persist_callback(self)

    def route(self, category: Category) -> tuple[Department, str]:
        primary = self.departments[DEPARTMENT_BY_CATEGORY[category]]
        backup = self.departments.get(primary.backup_department_id or "DEP-CEN", self.departments["DEP-CEN"])
        result = self.decisions.route(category, primary.department_id, primary.available,
            100 * min(1, primary.active_cases / max(1, primary.capacity)), backup.department_id, backup.available)
        target_id = "DEP-CEN" if result.department == "CENTRAL_QUEUE" else result.department
        return self.departments[target_id], "; ".join(result.reasons)

    def create(self, data: ComplaintCreate, *, now=None, elapsed_percent: float = 0) -> Complaint:
        with self.lock:
            now = now or utcnow()
            analysis = self.analyzer.analyze(data.description)
            category = data.category or analysis.category
            source = "USER" if data.category else "FALLBACK"
            confidence, urgency = analysis.confidence, analysis.urgency
            if data.category:
                confidence = 1.0
            p_score, p_level, p_reasons, p_result = self.decisions.priority(data.severity, data.customer_impact, urgency, category=category)
            department, routing_reason = self.route(category)
            duration = SLA_MINUTES[data.severity]
            start = now - timedelta(minutes=duration * elapsed_percent / 100)
            state = self.decisions.sla(start, duration, now)
            queue = 100 * min(1, department.active_cases / max(1, department.capacity))
            e_score, e_level, e_reasons, e_result = self.decisions.escalation(p_score, state["consumed_percent"], False, department.available, queue)
            self.next_id += 1
            cid = f"CMP-{self.next_id}"
            event = Event(event_type="COMPLAINT_CREATED", payload={"category_source": source}, created_at=now)
            complaint = Complaint(complaint_id=cid, customer_id=data.customer_id, description=data.description,
                category=category, category_source=source, category_confidence=confidence, severity=data.severity,
                customer_impact=data.customer_impact, urgency_tier=urgency, priority_score=p_score,
                priority_level=p_level, priority_reasons=p_reasons, department_id=department.department_id,
                routing_reason=routing_reason, sla_duration_minutes=duration, sla_started_at=start,
                sla_deadline=state["deadline"], escalation_score=e_score, escalation_level=e_level,
                escalation_reasons=e_reasons, created_at=now, updated_at=now, events=[event])
            self.complaints[cid] = complaint
            self.sla_cycles[cid] = [SLACycle(cycle=1, started_at=start, deadline=state["deadline"],
                duration_minutes=duration, policy_version=1, status="ACTIVE")]
            department.active_cases += 1
            return deepcopy(complaint)

    def refresh(self, complaint: Complaint, now=None, *, available=None, queue=None) -> dict:
        now = now or utcnow()
        state = self.decisions.sla(complaint.sla_started_at, complaint.sla_duration_minutes, now)
        dept = self.departments[complaint.department_id]
        available = dept.available if available is None else available
        queue = 100 * min(1, dept.active_cases / max(1, dept.capacity)) if queue is None else queue
        breached = max(0, -state["remaining_minutes"])
        score, level, reasons, result = self.decisions.escalation(complaint.priority_score, state["consumed_percent"], complaint.reopen_count > 0,
            available, queue, breached, stalled=complaint.status == Status.ASSIGNED and state["consumed_percent"] >= 50,
            reassignment_count=complaint.reassignment_count, incident_magnitude=complaint.incident_magnitude,
            time_remaining_minutes=state["remaining_minutes"])
        return {**state, "escalation_score": score, "escalation_level": level, "escalation_reasons": reasons}

    def get(self, cid: str) -> Complaint | None:
        with self.lock:
            complaint = self.complaints.get(cid)
            if not complaint:
                return None
            state = self.refresh(complaint)
            complaint.escalation_score, complaint.escalation_level = state["escalation_score"], state["escalation_level"]
            complaint.escalation_reasons, complaint.sla_deadline = state["escalation_reasons"], state["deadline"]
            return deepcopy(complaint)

    def seed(self) -> None:
        examples = [
            ("CUST-91", "Minor delivery delay; parcel has not arrived.", Level.LOW, Level.LOW, 96),
            ("CUST-92", "Unauthorized payment charged to my card, urgent help needed.", Level.CRITICAL, Level.HIGH, 2),
            ("CUST-93", "Refund is still pending after approval.", Level.HIGH, Level.HIGH, 82),
            ("CUST-94", "My account is locked and I cannot sign in.", Level.HIGH, Level.HIGH, 35),
            ("CUST-95", "The app crashes whenever checkout opens.", Level.MEDIUM, Level.MEDIUM, 68),
        ]
        for customer, description, severity, impact, consumed in examples:
            self.create(ComplaintCreate(customer_id=customer, description=description, severity=severity, customer_impact=impact), elapsed_percent=consumed)


store = Store()
