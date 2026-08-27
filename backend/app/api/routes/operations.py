from fastapi import APIRouter, Depends, Query

from ...core.auth import Actor, require_roles
from ...models import AvailabilityUpdate
from ...schemas.complaints import SimulationRequestV1
from ...services.complaints import ComplaintService
from ..dependencies import get_complaint_service

router = APIRouter(tags=["operations"])


@router.get("/dashboard")
def dashboard(actor: Actor | None = Depends(require_roles("operator", "admin")), service: ComplaintService = Depends(get_complaint_service)):
    return service.dashboard()


@router.get("/priority-queue")
def priority_queue(limit: int = Query(50, ge=1, le=200), actor: Actor | None = Depends(require_roles("operator", "admin")), service: ComplaintService = Depends(get_complaint_service)):
    return {"items": service.priority_queue(limit), "ranking": "priority_score DESC, created_at ASC"}


@router.get("/escalation-queue")
def escalation_queue(limit: int = Query(50, ge=1, le=200), actor: Actor | None = Depends(require_roles("operator", "admin")), service: ComplaintService = Depends(get_complaint_service)):
    return {"items": service.escalation_queue(limit), "ranking": "escalation_score DESC, created_at ASC"}


@router.post("/simulate")
def simulate(request: SimulationRequestV1, actor: Actor | None = Depends(require_roles("operator", "admin")), service: ComplaintService = Depends(get_complaint_service)):
    return service.simulate(request)


@router.get("/departments")
def departments(actor: Actor | None = Depends(require_roles("operator", "admin")), service: ComplaintService = Depends(get_complaint_service)):
    return service.repository.departments()


@router.get("/incidents")
def incidents(actor: Actor | None = Depends(require_roles("operator", "admin")), service: ComplaintService = Depends(get_complaint_service)):
    return {"items": service.incidents()}


@router.get("/complaints/{complaint_id}/relationships")
def relationships(complaint_id: str, service: ComplaintService = Depends(get_complaint_service)):
    return {"items": service.relationships(complaint_id)}


@router.patch("/departments/{department_id}/availability")
def department_availability(department_id: str, request: AvailabilityUpdate, actor: Actor | None = Depends(require_roles("admin")),
                            service: ComplaintService = Depends(get_complaint_service)):
    return service.set_department_availability(department_id, request.available)


@router.post("/operations/evaluate-escalations")
def evaluate_escalations(actor: Actor | None = Depends(require_roles("admin")), service: ComplaintService = Depends(get_complaint_service)):
    return service.evaluate_all()
