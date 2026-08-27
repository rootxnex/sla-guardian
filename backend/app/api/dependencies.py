from ..core.container import container
from ..services.complaints import ComplaintService

complaint_service = container.complaints


def get_complaint_service() -> ComplaintService:
    return complaint_service
