from datetime import timedelta

from app.engine import utcnow
from app.models import Level, Status
from app.repositories.complaints import MemoryComplaintRepository
from app.schemas.complaints import ComplaintCreateRequest, ComplaintUpdateRequest
from app.services.complaints import ComplaintService
from app.store import Store


def service() -> ComplaintService:
    store = Store()
    return ComplaintService(MemoryComplaintRepository(store), store)


def create(svc, customer, description, severity="MEDIUM", impact="MEDIUM", category=None, sla=None):
    return svc.create(ComplaintCreateRequest(customer_id=customer, title=description[:80], description=description,
        severity=severity, customer_impact=impact, category=category, sla_duration_minutes=sla))


def test_hidden_low_priority_near_breach_escalates_independently():
    svc = service()
    complaint = next(item for item in svc.priority_queue() if item["description"].startswith("Minor delivery"))
    assert complaint["priority"]["level"] == "LOW"
    assert complaint["sla"]["consumed_percent"] >= 96
    assert complaint["escalation"]["level"] in {"L1", "L2", "L3"}
    # At 96% of a 24-hour SLA there are still ~58 minutes; the engine must not
    # falsely claim that only a few minutes remain.
    assert not any("Only 4.0 minutes remaining" in reason for reason in complaint["escalation"]["reasons"])


def test_hidden_new_critical_is_normally_not_escalated():
    svc = service()
    complaint = create(svc, "H-CRIT", "Unauthorized payment charged and urgent fraud detected", "CRITICAL", "HIGH")
    assert complaint["priority"]["level"] == "CRITICAL"
    assert complaint["sla"]["consumed_percent"] < 1
    assert complaint["escalation"]["level"] == "NORMAL"


def test_hidden_reopen_preserves_completed_cycle_and_starts_cycle_two():
    svc = service()
    complaint = create(svc, "H-REOPEN", "My account is locked and login fails", "HIGH", "HIGH")
    cid = complaint["complaint_id"]
    svc.update(cid, ComplaintUpdateRequest(status="IN_PROGRESS"))
    svc.update(cid, ComplaintUpdateRequest(status="RESOLVED"))
    reopened = svc.update(cid, ComplaintUpdateRequest(status="REOPENED", reason="Issue returned"))
    assert reopened["reopen_count"] == 1 and reopened["sla"]["cycle"] == 2
    assert len(reopened["sla_cycles"]) == 2
    assert reopened["sla_cycles"][0]["status"] == "COMPLETED"
    assert reopened["sla_cycles"][1]["status"] == "ACTIVE"


def test_hidden_department_unavailable_reroutes_existing_complaints():
    svc = service()
    payment = create(svc, "H-ROUTE", "Payment failed and money was deducted", "HIGH", "HIGH", "PAYMENT")
    result = svc.set_department_availability("DEP-PAY", False)
    updated = svc.serialize(svc.require(payment["complaint_id"]))
    assert payment["complaint_id"] in result["rerouted_complaints"]
    assert updated["department_id"] == "DEP-FIN"
    assert any(event["event_type"] == "DEPARTMENT_REROUTED" for event in updated["events"])


def test_hidden_duplicate_is_linked_not_deleted():
    svc = service()
    first = create(svc, "H-DUP", "₹5000 deducted but order failed", "HIGH", "HIGH", "PAYMENT")
    second = create(svc, "H-DUP", "Money debited but checkout did not create my order", "HIGH", "HIGH", "PAYMENT")
    assert second["duplicate_of"] == first["complaint_id"]
    assert len(svc.store.complaints) >= 2
    assert any(item["relationship_type"] == "DUPLICATE" for item in second["relationships"])


def test_hidden_cross_customer_reports_form_emerging_incident():
    svc = service()
    create(svc, "H-INC-1", "Payment processing failed and money deducted", "HIGH", "HIGH", "PAYMENT")
    create(svc, "H-INC-2", "Checkout failed after amount was debited", "HIGH", "HIGH", "PAYMENT")
    third = create(svc, "H-INC-3", "Order payment failed and money was charged", "HIGH", "HIGH", "PAYMENT")
    assert third["incident_id"] is not None
    assert svc.incidents()[0]["status"] == "EMERGING"
    assert svc.incidents()[0]["related_count"] >= 3


def test_hidden_missing_category_uses_analyzer_fallback():
    svc = service()
    complaint = create(svc, "H-CAT", "Refund has not arrived after approval", "MEDIUM", "MEDIUM")
    assert complaint["category"] == "REFUND"
    assert complaint["category_source"] == "FALLBACK"


def test_hidden_sla_change_recalculates_and_audits_old_and_new_values():
    svc = service()
    complaint = create(svc, "H-SLA", "Delivery has been delayed for several days", "MEDIUM", "MEDIUM", "DELIVERY", 480)
    cid, old_deadline = complaint["complaint_id"], complaint["sla"]["deadline"]
    updated = svc.update(cid, ComplaintUpdateRequest(sla_duration_minutes=240, reason="Policy tightened"))
    event = updated["events"][-1]
    changes = event["payload"]["changes"]
    assert updated["sla"]["policy_version"] == 2
    assert updated["sla"]["deadline"] != old_deadline
    assert changes["sla_duration_minutes"] == {"from": 480, "to": 240}
    assert changes["sla_policy_version"] == {"from": 1, "to": 2}


def test_hidden_already_escalated_is_idempotent_until_level_increases():
    svc = service()
    complaint = next(item for item in svc.priority_queue() if item["description"].startswith("Minor delivery"))
    cid = complaint["complaint_id"]
    first = svc.evaluate_escalation(cid)
    second = svc.evaluate_escalation(cid)
    records = [record for key, record in svc.store.escalation_records.items() if key[0] == cid]
    assert first is not None and second is None
    assert len(records) == 1


def test_scheduler_style_evaluation_is_safe_to_repeat():
    svc = service()
    first, second = svc.evaluate_all(), svc.evaluate_all()
    assert first["new_escalations"] >= 1
    assert second["new_escalations"] == 0
