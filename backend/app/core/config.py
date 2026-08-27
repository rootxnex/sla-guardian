from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _load_local_environment() -> None:
    """Load backend/.env for local development without replacing shell settings.

    Deployment platforms should provide environment variables directly.  This
    small loader keeps the documented local `cp .env.example .env` workflow
    working without adding a runtime dependency or ever logging secret values.
    """
    if os.getenv("SLA_GUARDIAN_SKIP_ENV_FILE") == "1":
        return
    env_file = Path(__file__).resolve().parents[2] / ".env"
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key and key.replace("_", "").isalnum():
            os.environ.setdefault(key, value.strip().strip('"').strip("'"))


_load_local_environment()


def _origins(value: str) -> tuple[str, ...]:
    return tuple(origin.strip().rstrip("/") for origin in value.split(",") if origin.strip())


def _persistence_backend(value: str) -> str:
    backend = value.strip().lower()
    if backend not in {"memory", "postgres"}:
        raise ValueError("PERSISTENCE_BACKEND must be 'memory' or 'postgres'")
    return backend


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "SLA Guardian")
    environment: str = os.getenv("APP_ENV", "development")
    database_url: str | None = os.getenv("DATABASE_URL")
    persistence_backend: str = _persistence_backend(os.getenv("PERSISTENCE_BACKEND", "memory"))
    frontend_origins: tuple[str, ...] = _origins(os.getenv("FRONTEND_ORIGINS", "http://localhost:3000,http://localhost:8000"))
    max_request_bytes: int = int(os.getenv("MAX_REQUEST_BYTES", "1048576"))
    seed_demo_data: bool = os.getenv("SEED_DEMO_DATA", "true").lower() in {"1", "true", "yes"}
    escalation_interval_seconds: int = int(os.getenv("ESCALATION_INTERVAL_SECONDS", "60"))
    enable_escalation_scheduler: bool = os.getenv("ENABLE_ESCALATION_SCHEDULER", "true").lower() in {"1", "true", "yes"}
    auth_required: bool = os.getenv("AUTH_REQUIRED", "false").lower() in {"1", "true", "yes"}


settings = Settings()
