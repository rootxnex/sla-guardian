from copy import deepcopy

from fastapi import HTTPException
from pydantic import ValidationError

from app.main import create_complaint, dashboard, simulate, update_status
from app.models import ComplaintCreate, Level, SimulationRequest, Status, StatusUpdate
from app.store import store


def test_health_and_dashboard_have_separate_queues():
    data = dashboard()
    assert data["priority_queue"][0]["priority_score"] >= data["priority_queue"][-1]["priority_score"]
    assert data["escalation_queue"][0]["escalation_score"] >= data["escalation_queue"][-1]["escalation_score"]


def test_missing_category_uses_fallback_classifier():
    data = create_complaint(ComplaintCreate(customer_id="T-1", description="Money was deducted but checkout failed", severity=Level.HIGH, customer_impact=Level.HIGH))
    assert data["category"] == "PAYMENT"
    assert data["category_source"] == "FALLBACK"


def test_department_unavailable_routes_to_backup():
    payments = store.departments["DEP-PAY"]
    original_available, original_cases = payments.available, payments.active_cases
    try:
        payments.available = False
        data = create_complaint(ComplaintCreate(customer_id="T-2", description="Payment charged twice", severity=Level.MEDIUM, customer_impact=Level.MEDIUM))
        assert data["department"]["department_id"] == "DEP-FIN"
    finally:
        payments.available, payments.active_cases = original_available, original_cases


def test_counterfactual_does_not_mutate_real_complaint():
    cid = next(iter(store.complaints))
    before = deepcopy(store.complaints[cid])
    result = simulate(cid, SimulationRequest(wait_minutes=30))
    assert result["simulated"]["escalation_score"] >= result["current"]["escalation_score"]
    after = store.complaints[cid]
    assert after.sla_started_at == before.sla_started_at
    assert after.reopen_count == before.reopen_count


def test_invalid_status_transition_is_rejected():
    cid = next(iter(store.complaints))
    try:
        update_status(cid, StatusUpdate(status=Status.CLOSED))
        assert False, "invalid transition should fail"
    except HTTPException as exc:
        assert exc.status_code == 409


def test_validation_rejects_unknown_enum():
    try:
        ComplaintCreate.model_validate({"customer_id": "T-3", "description": "A sufficiently long description", "severity": "EXTREME", "customer_impact": "HIGH"})
        assert False, "unknown enum should fail"
    except ValidationError:
        pass
