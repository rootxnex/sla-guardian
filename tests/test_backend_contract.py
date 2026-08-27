from copy import deepcopy

import pytest
from pydantic import ValidationError

from app.api.dependencies import complaint_service
from app.core.container import container
from app.main import app
from app.schemas.complaints import (ComplaintCreateRequest, ComplaintFilters,
                                    ComplaintUpdateRequest, SimulationRequestV1)


def test_required_v1_routes_are_registered():
    paths = app.openapi()["paths"]
    routes = {(method.upper(), path) for path, operations in paths.items() for method in operations}
    required = {
        ("POST", "/api/v1/complaints"), ("GET", "/api/v1/complaints"),
        ("GET", "/api/v1/complaints/{complaint_id}"), ("PATCH", "/api/v1/complaints/{complaint_id}"),
        ("GET", "/api/v1/dashboard"), ("GET", "/api/v1/priority-queue"),
        ("GET", "/api/v1/escalation-queue"), ("POST", "/api/v1/simulate"),
        ("GET", "/api/v1/incidents"), ("POST", "/api/v1/operations/evaluate-escalations"),
    }
    assert required <= routes


def test_application_container_connects_all_runtime_adapters():
    assert container.complaints is complaint_service
    assert container.store.analyzer is container.analyzer
    assert container.store.decisions is container.decisions
    assert container.repository.store is container.store


def test_create_contract_returns_independent_decisions_and_timeline():
    result = complaint_service.create(ComplaintCreateRequest(customer_id="BACKEND-1", title="Payment deducted",
        description="Money was deducted but checkout failed", severity="HIGH", customer_impact="HIGH"))
    assert result["category"] == "PAYMENT"
    assert result["priority"]["score"] == result["priority_score"]
    assert result["escalation"]["score"] == result["escalation"]["risk_score"]
    assert result["sla"]["consumed_percent"] == result["sla"]["consumed_percentage"]
    assert result["events"][0]["event_type"] == "COMPLAINT_CREATED"
    assert result["version"] == 1


def test_list_contract_filters_and_paginates():
    result = complaint_service.list(ComplaintFilters(category="PAYMENT", limit=2, offset=0))
    assert set(result) == {"items", "total", "limit", "offset"}
    assert len(result["items"]) <= 2
    assert all(item["category"] == "PAYMENT" for item in result["items"])


def test_update_uses_optimistic_version_and_records_event():
    created = complaint_service.create(ComplaintCreateRequest(customer_id="BACKEND-2", title="Account locked",
        description="My account is locked and I cannot sign in", severity="HIGH", customer_impact="HIGH"))
    updated = complaint_service.update(created["complaint_id"], ComplaintUpdateRequest(status="IN_PROGRESS", expected_version=1, reason="Accepted"))
    assert updated["status"] == "IN_PROGRESS" and updated["version"] == 2
    with pytest.raises(Exception, match="modified by another request"):
        complaint_service.update(created["complaint_id"], ComplaintUpdateRequest(title="New title", expected_version=1))


def test_simulation_is_read_only():
    complaint_id = next(iter(complaint_service.store.complaints))
    before = deepcopy(complaint_service.store.complaints[complaint_id])
    result = complaint_service.simulate(SimulationRequestV1(complaint_id=complaint_id, wait_minutes=30, queue_load_percent=90))
    after = complaint_service.store.complaints[complaint_id]
    assert result["simulated"]["escalation_score"] >= result["current"]["escalation_score"]
    assert before == after


def test_request_schemas_reject_empty_patch_and_oversized_values():
    with pytest.raises(ValidationError):
        ComplaintUpdateRequest(reason="nothing to update")
    with pytest.raises(ValidationError):
        ComplaintCreateRequest(customer_id="x", title="ok title", description="short", severity="HIGH", customer_impact="HIGH")
