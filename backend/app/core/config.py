from __future__ import annotations

import os
from dataclasses import dataclass


def _origins(value: str) -> tuple[str, ...]:
    return tuple(origin.strip().rstrip("/") for origin in value.split(",") if origin.strip())


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "SLA Guardian")
    environment: str = os.getenv("APP_ENV", "development")
    database_url: str | None = os.getenv("DATABASE_URL")
    frontend_origins: tuple[str, ...] = _origins(os.getenv("FRONTEND_ORIGINS", "http://localhost:3000,http://localhost:8000"))
    max_request_bytes: int = int(os.getenv("MAX_REQUEST_BYTES", "1048576"))
    seed_demo_data: bool = os.getenv("SEED_DEMO_DATA", "true").lower() in {"1", "true", "yes"}
    escalation_interval_seconds: int = int(os.getenv("ESCALATION_INTERVAL_SECONDS", "60"))
    enable_escalation_scheduler: bool = os.getenv("ENABLE_ESCALATION_SCHEDULER", "true").lower() in {"1", "true", "yes"}


settings = Settings()
