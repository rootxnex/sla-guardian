from __future__ import annotations

from copy import deepcopy
from datetime import timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .engine import sla_state, utcnow
from .models import AvailabilityUpdate, ComplaintCreate, Event, ReopenRequest, SimulationRequest, Status, StatusUpdate
from .store import store

app = FastAPI(title="ResolveIQ — SLA Guardian", version="1.0.0", description="Explainable complaint decision intelligence")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://localhost:8000"], allow_methods=["*"], allow_headers=["*"])


def require_complaint(cid: str):
    complaint = store.get(cid)
    if not complaint:
        raise HTTPException(404, "Complaint not found")
    return complaint


def public_complaint(complaint):
    data = complaint.model_dump(mode="json")
    state = store.refresh(complaint)
    data["sla"] = {"duration_minutes": complaint.sla_duration_minutes, "started_at": complaint.sla_started_at,
        "deadline": state["deadline"], "consumed_percent": state["consumed_percent"], "remaining_minutes": state["remaining_minutes"],
        "policy_version": complaint.sla_policy_version}
    data["priority"] = {"score": complaint.priority_score, "level": complaint.priority_level, "reasons": complaint.priority_reasons}
    data["escalation"] = {"risk_score": state["escalation_score"], "level": state["escalation_level"], "reasons": state["escalation_reasons"]}
    data["department"] = store.departments[complaint.department_id].model_dump()
    return data


@app.get("/api/v1/health")
def health():
    return {"status": "ok", "service": "resolveiq-api"}


@app.post("/api/v1/complaints", status_code=201)
def create_complaint(data: ComplaintCreate):
    return public_complaint(store.create(data))


@app.get("/api/v1/complaints")
def list_complaints():
    return [public_complaint(c) for c in (store.get(cid) for cid in store.complaints) if c]


@app.get("/api/v1/complaints/{cid}")
def get_complaint(cid: str):
    return public_complaint(require_complaint(cid))


@app.patch("/api/v1/complaints/{cid}/status")
def update_status(cid: str, data: StatusUpdate):
    with store.lock:
        complaint = store.complaints.get(cid)
        if not complaint:
            raise HTTPException(404, "Complaint not found")
        allowed = {Status.ASSIGNED: {Status.IN_PROGRESS}, Status.IN_PROGRESS: {Status.RESOLVED}, Status.RESOLVED: {Status.CLOSED, Status.REOPENED}, Status.CLOSED: {Status.REOPENED}, Status.REOPENED: {Status.IN_PROGRESS}}
        if data.status not in allowed.get(complaint.status, set()):
            raise HTTPException(409, f"Invalid transition: {complaint.status.value} → {data.status.value}")
        old = complaint.status
        complaint.status, complaint.updated_at = data.status, utcnow()
        complaint.events.append(Event(event_type="STATUS_CHANGED", payload={"from": old.value, "to": data.status.value}, created_at=complaint.updated_at))
    return public_complaint(require_complaint(cid))


@app.post("/api/v1/complaints/{cid}/reopen")
def reopen(cid: str, data: ReopenRequest):
    with store.lock:
        complaint = store.complaints.get(cid)
        if not complaint:
            raise HTTPException(404, "Complaint not found")
        if complaint.status not in {Status.RESOLVED, Status.CLOSED}:
            raise HTTPException(409, "Only resolved or closed complaints can be reopened")
        now = utcnow()
        complaint.status, complaint.reopen_count, complaint.sla_cycle = Status.REOPENED, complaint.reopen_count + 1, complaint.sla_cycle + 1
        complaint.sla_started_at, complaint.sla_deadline, complaint.stored_escalation_level = now, now + timedelta(minutes=complaint.sla_duration_minutes), 0
        complaint.updated_at = now
        complaint.events.append(Event(event_type="REOPENED", payload={"reason": data.reason, "sla_cycle": complaint.sla_cycle}, created_at=now))
    return public_complaint(require_complaint(cid))


@app.post("/api/v1/complaints/{cid}/simulate")
def simulate(cid: str, data: SimulationRequest):
    complaint = require_complaint(cid)
    current = store.refresh(complaint)
    simulated = deepcopy(complaint)
    simulated_now = utcnow() + timedelta(minutes=data.wait_minutes)
    if data.new_sla_duration_minutes:
        simulated.sla_duration_minutes = data.new_sla_duration_minutes
    if data.mark_reopened:
        simulated.reopen_count += 1
    future = store.refresh(simulated, simulated_now, available=data.department_available, queue=data.queue_load_percent)
    delta = round(future["escalation_score"] - current["escalation_score"], 1)
    crossed = current["escalation_level"] == "NORMAL" and future["escalation_level"] != "NORMAL"
    action = "ESCALATE_NOW" if crossed or future["escalation_level"].startswith("ESCALATE") else "MONITOR"
    reason = f"Waiting {data.wait_minutes} minutes raises risk by {delta} points to {future['escalation_level']}."
    return {"scenario": data, "current": current, "simulated": future, "changes": [{"field": "escalation_risk", "from": current["escalation_score"], "to": future["escalation_score"]}], "recommendation": {"action": action, "reason": reason}}


@app.get("/api/v1/dashboard")
def dashboard():
    complaints = [require_complaint(cid) for cid in store.complaints]
    unresolved = [c for c in complaints if c.status not in {Status.RESOLVED, Status.CLOSED}]
    enriched = [(c, store.refresh(c)) for c in unresolved]
    return {
        "stats": {"open": len(unresolved), "critical": sum(c.priority_level.value == "CRITICAL" for c in unresolved),
            "sla_at_risk": sum(s["escalation_score"] >= 60 for c, s in enriched), "breached": sum(s["consumed_percent"] >= 100 for c, s in enriched)},
        "priority_queue": [{"complaint_id": c.complaint_id, "description": c.description, "category": c.category, "priority_score": c.priority_score, "priority_level": c.priority_level, "status": c.status} for c, s in sorted(enriched, key=lambda x: x[0].priority_score, reverse=True)],
        "escalation_queue": [{"complaint_id": c.complaint_id, "description": c.description, "category": c.category, "priority_score": c.priority_score, "escalation_score": s["escalation_score"], "escalation_level": s["escalation_level"], "sla_consumed_percent": s["consumed_percent"], "remaining_minutes": s["remaining_minutes"]} for c, s in sorted(enriched, key=lambda x: x[1]["escalation_score"], reverse=True)],
        "incidents": [{"incident_cluster_id": "INC-003", "title": "Payment processing failures", "related_count": 4, "status": "EMERGING"}],
    }


@app.get("/api/v1/departments")
def departments():
    return list(store.departments.values())


@app.patch("/api/v1/departments/{department_id}/availability")
def availability(department_id: str, data: AvailabilityUpdate):
    if department_id not in store.departments:
        raise HTTPException(404, "Department not found")
    store.departments[department_id].available = data.available
    return store.departments[department_id]


frontend = Path(__file__).resolve().parents[2] / "frontend"
if frontend.exists():
    app.mount("/assets", StaticFiles(directory=frontend / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(frontend / "index.html")
