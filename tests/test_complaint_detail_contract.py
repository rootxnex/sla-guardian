from pathlib import Path

from app.models import Status
from app.repositories.complaints import MemoryComplaintRepository
from app.schemas.complaints import ComplaintCreateRequest, ComplaintUpdateRequest
from app.services.complaints import ComplaintService
from app.store import Store


def make_service() -> ComplaintService:
    store = Store()
    return ComplaintService(MemoryComplaintRepository(store), store)


def test_detail_contract_contains_all_operator_explanations_and_lifecycle_signals():
    service = make_service()
    first = service.create(ComplaintCreateRequest(
        customer_id="DETAIL-1", title="Payment deducted", description="Money was deducted but checkout failed",
        category="PAYMENT", severity="HIGH", customer_impact="HIGH"))
    second = service.create(ComplaintCreateRequest(
        customer_id="DETAIL-1", title="Payment debited", description="Money debited but checkout did not create my order",
        category="PAYMENT", severity="HIGH", customer_impact="HIGH"))
    complaint_id = second["complaint_id"]
    service.update(complaint_id, ComplaintUpdateRequest(status=Status.IN_PROGRESS, reason="Assigned"))
    service.update(complaint_id, ComplaintUpdateRequest(status=Status.RESOLVED, reason="Resolved"))
    detail = service.update(complaint_id, ComplaintUpdateRequest(status=Status.REOPENED, reason="Issue returned"))

    assert detail["category"] == "PAYMENT"
    assert detail["category_source"] in {"USER", "FALLBACK"}
    assert detail["department"]["name"]
    assert detail["priority"]["score"] >= 0 and detail["priority"]["reasons"]
    assert detail["sla"]["deadline"] and detail["sla"]["remaining_minutes"] >= 0
    assert detail["escalation"]["risk_score"] >= 0 and detail["escalation"]["reasons"]
    assert detail["status"] == "REOPENED" and detail["reopen_count"] == 1
    assert detail["duplicate_of"] == first["complaint_id"]
    assert any(item["relationship_type"] == "DUPLICATE" for item in detail["relationships"])
    assert any(event["event_type"] == "COMPLAINT_UPDATED" for event in detail["events"])


def test_inspector_renders_required_detail_concepts():
    source = (Path(__file__).resolve().parents[1] / "frontend" / "assets" / "app.js").read_text()
    for concept in (
        "DETECTED CATEGORY", "ASSIGNED DEPARTMENT", "REOPEN COUNT", "SLA DEADLINE",
        "WORK PRIORITY", "ESCALATION RISK", "Status & decision history", "Duplicate signal detected",
    ):
        assert concept in source
