from fastapi import APIRouter, Depends, Query, status

from ...models import Category, Level, Status
from ...schemas.complaints import ComplaintCreateRequest, ComplaintFilters, ComplaintUpdateRequest
from ...services.complaints import ComplaintService
from ..dependencies import get_complaint_service

router = APIRouter(prefix="/complaints", tags=["complaints"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_complaint(request: ComplaintCreateRequest, service: ComplaintService = Depends(get_complaint_service)):
    return service.create(request)


@router.get("")
def list_complaints(status_filter: Status | None = Query(None, alias="status"), category: Category | None = None,
                    department_id: str | None = None, priority_level: Level | None = None,
                    escalation_level: str | None = None, search: str | None = Query(None, max_length=200),
                    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
                    service: ComplaintService = Depends(get_complaint_service)):
    return service.list(ComplaintFilters(status=status_filter, category=category, department_id=department_id,
        priority_level=priority_level, escalation_level=escalation_level, search=search, limit=limit, offset=offset))


@router.get("/{complaint_id}")
def get_complaint(complaint_id: str, service: ComplaintService = Depends(get_complaint_service)):
    return service.serialize(service.require(complaint_id))


@router.patch("/{complaint_id}")
def update_complaint(complaint_id: str, request: ComplaintUpdateRequest,
                     service: ComplaintService = Depends(get_complaint_service)):
    return service.update(complaint_id, request)
