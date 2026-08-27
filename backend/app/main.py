from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .api.dependencies import complaint_service
from .api.routes import auth_router, complaints_router, operations_router
from .core.config import settings
from .core.errors import DomainError
from .core.middleware import RequestSizeLimitMiddleware
from .models import AvailabilityUpdate, ComplaintCreate, ReopenRequest, SimulationRequest, StatusUpdate
from .schemas.complaints import ComplaintCreateRequest, ComplaintUpdateRequest, SimulationRequestV1


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        async def escalation_loop():
            while True:
                complaint_service.evaluate_all()
                await asyncio.sleep(max(5, settings.escalation_interval_seconds))

        task = asyncio.create_task(escalation_loop()) if settings.enable_escalation_scheduler else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

    application = FastAPI(title=settings.app_name, version="1.2.0", lifespan=lifespan,
        description="Explainable complaint management, routing, SLA, and escalation API")
    application.add_middleware(RequestSizeLimitMiddleware, max_bytes=settings.max_request_bytes)
    application.add_middleware(CORSMiddleware, allow_origins=list(settings.frontend_origins),
        allow_credentials=False, allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Accept", "Authorization", "Content-Type", "If-Match"])

    @application.exception_handler(DomainError)
    async def domain_error_handler(_: Request, exc: DomainError):
        return JSONResponse({"error": {"code": exc.code, "message": exc.message}}, status_code=exc.status_code)

    @application.exception_handler(RequestValidationError)
    async def validation_error_handler(_: Request, exc: RequestValidationError):
        fields = [{"field": ".".join(str(part) for part in error["loc"][1:]), "message": error["msg"]} for error in exc.errors()]
        return JSONResponse({"error": {"code": "validation_error", "message": "Request validation failed", "fields": fields}}, status_code=422)

    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(complaints_router, prefix="/api/v1")
    application.include_router(operations_router, prefix="/api/v1")

    @application.get("/api/v1/health", tags=["system"])
    def health():
        persistence_ready = settings.persistence_backend == "memory" or bool(settings.database_url)
        return {"status": "ok", "service": "sla-guardian-api", "version": application.version,
                "persistence": settings.persistence_backend,
                "persistence_ready": persistence_ready,
                "postgresql_configured": bool(settings.database_url),
                "scheduler": "enabled" if settings.enable_escalation_scheduler else "disabled"}

    # Backward-compatible routes used by the existing frontend.
    @application.patch("/api/v1/complaints/{complaint_id}/status", include_in_schema=False)
    def status_alias(complaint_id: str, request: StatusUpdate):
        return complaint_service.update(complaint_id, ComplaintUpdateRequest(status=request.status))

    @application.post("/api/v1/complaints/{complaint_id}/reopen", include_in_schema=False)
    def reopen_alias(complaint_id: str, request: ReopenRequest):
        return complaint_service.update(complaint_id, ComplaintUpdateRequest(status="REOPENED", reason=request.reason))

    @application.post("/api/v1/complaints/{complaint_id}/simulate", include_in_schema=False)
    def simulate_alias(complaint_id: str, request: SimulationRequest):
        return complaint_service.simulate(SimulationRequestV1(complaint_id=complaint_id, **request.model_dump()))

    frontend = Path(__file__).resolve().parents[2] / "frontend"
    if frontend.exists():
        application.mount("/assets", StaticFiles(directory=frontend / "assets"), name="assets")

        @application.get("/", include_in_schema=False)
        def index():
            return FileResponse(frontend / "index.html")
    return application


app = create_app()


# Direct-call compatibility helpers retained for the original unit tests.
def create_complaint(data: ComplaintCreate):
    return complaint_service.create(ComplaintCreateRequest(customer_id=data.customer_id,
        title=data.description[:80], description=data.description, category=data.category,
        severity=data.severity, customer_impact=data.customer_impact))


def dashboard():
    return complaint_service.dashboard()


def simulate(complaint_id: str, data: SimulationRequest):
    return complaint_service.simulate(SimulationRequestV1(complaint_id=complaint_id, **data.model_dump()))


def update_status(complaint_id: str, data: StatusUpdate):
    try:
        return complaint_service.update(complaint_id, ComplaintUpdateRequest(status=data.status))
    except DomainError as exc:
        raise HTTPException(exc.status_code, exc.message) from exc
