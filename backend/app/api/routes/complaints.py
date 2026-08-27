from fastapi import APIRouter, Depends, Query, status

from ...core.auth import Actor, require_roles
from ...models import Category, Level, Status
from ...schemas.complaints import ComplaintCreateRequest, ComplaintFilters, ComplaintUpdateRequest
from ...services.complaints import ComplaintService
from ..dependencies import get_complaint_service

router = APIRouter(prefix="/complaints", tags=["complaints"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_complaint(request: ComplaintCreateRequest, actor: Actor | None = Depends(require_roles("customer", "operator", "admin")), service: ComplaintService = Depends(get_complaint_service)):
    if actor and actor.role == "customer" and request.customer_id != actor.customer_id:
        from fastapi import HTTPException
        raise HTTPException(403, "Customers may create complaints only for themselves")
    return service.create(request)


@router.get("")
def list_complaints(status_filter: Status | None = Query(None, alias="status"), category: Category | None = None,
                    department_id: str | None = None, priority_level: Level | None = None,
                    escalation_level: str | None = None, search: str | None = Query(None, max_length=200),
                    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
                    actor: Actor | None = Depends(require_roles("customer", "operator", "admin")), service: ComplaintService = Depends(get_complaint_service)):
    result = service.list(ComplaintFilters(status=status_filter, category=category, department_id=department_id,
        priority_level=priority_level, escalation_level=escalation_level, search=search, limit=limit, offset=offset))
    if actor and actor.role == "customer":
        result["items"] = [item for item in result["items"] if item["customer_id"] == actor.customer_id]
        result["total"] = len(result["items"])
    return result


@router.get("/{complaint_id}")
def get_complaint(complaint_id: str, actor: Actor | None = Depends(require_roles("customer", "operator", "admin")), service: ComplaintService = Depends(get_complaint_service)):
    complaint = service.serialize(service.require(complaint_id))
    if actor and actor.role == "customer" and complaint["customer_id"] != actor.customer_id:
        from fastapi import HTTPException
        raise HTTPException(403, "Customers may view only their own complaints")
    return complaint


@router.get("/{complaint_id}/enrichment")
def complaint_enrichment(complaint_id: str, actor: Actor | None = Depends(require_roles("operator", "admin")),
                          service: ComplaintService = Depends(get_complaint_service)):
    return service.enrichment(complaint_id)


@router.patch("/{complaint_id}")
def update_complaint(complaint_id: str, request: ComplaintUpdateRequest, actor: Actor | None = Depends(require_roles("operator", "admin")),
                     service: ComplaintService = Depends(get_complaint_service)):
    return service.update(complaint_id, request)
