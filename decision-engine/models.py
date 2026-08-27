"""Immutable input/output contracts shared by decision functions."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from math import isfinite


class PriorityLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class EscalationLevel(str, Enum):
    NORMAL = "NORMAL"
    WATCH = "WATCH"
    L1 = "L1"
    L2 = "L2"
    L3 = "L3"


def validate_score(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    if not 0 <= value <= 100:
        raise ValueError(f"{name} must be between 0 and 100")
    return float(value)


def bound_external_signal(value: float, *, default: float = 0.0) -> float:
    """Sanitize an untrusted AI/external signal before constructing an input.

    Non-numeric and non-finite values use a safe default; numeric values clamp to
    0..100. Core input models remain strict and never silently clamp raw values.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        return validate_score("default", default)
    return min(100.0, max(0.0, float(value)))


@dataclass(frozen=True)
class PriorityInput:
    severity: float
    public_impact: float
    safety_risk: float = 0.0
    affected_population: float = 0.0
    critical_infrastructure: float = 0.0
    incident_signal: float = 0.0
    category_importance: float = 0.0

    def __post_init__(self) -> None:
        for name, value in vars(self).items():
            validate_score(name, value)


@dataclass(frozen=True)
class EscalationInput:
    sla_consumed_percent: float
    priority_score: float
    time_remaining_minutes: float
    breached_minutes: float = 0.0
    stalled: bool = False
    reassignment_count: int = 0
    incident_magnitude: float = 0.0

    def __post_init__(self) -> None:
        if not isinstance(self.sla_consumed_percent, (int, float)) or not isfinite(self.sla_consumed_percent) or self.sla_consumed_percent < 0:
            raise ValueError("sla_consumed_percent must be finite and non-negative")
        validate_score("priority_score", self.priority_score)
        validate_score("incident_magnitude", self.incident_magnitude)
        if not isinstance(self.time_remaining_minutes, (int, float)) or not isfinite(self.time_remaining_minutes):
            raise ValueError("time_remaining_minutes must be finite")
        if not isinstance(self.breached_minutes, (int, float)) or not isfinite(self.breached_minutes) or self.breached_minutes < 0:
            raise ValueError("breached_minutes must be finite and non-negative")
        if not isinstance(self.stalled, bool):
            raise ValueError("stalled must be boolean")
        if isinstance(self.reassignment_count, bool) or not isinstance(self.reassignment_count, int) or self.reassignment_count < 0:
            raise ValueError("reassignment_count must be a non-negative integer")


@dataclass(frozen=True)
class SLAInput:
    started_at: datetime
    duration_minutes: int
    now: datetime

    def __post_init__(self) -> None:
        if self.duration_minutes <= 0:
            raise ValueError("duration_minutes must be greater than zero")
        if self.started_at.tzinfo is None or self.now.tzinfo is None:
            raise ValueError("started_at and now must be timezone-aware")


@dataclass(frozen=True)
class DecisionResult:
    score: float
    level: str
    reasons: tuple[str, ...]
    rule_version: str
    components: dict[str, float] = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {"score": self.score, "level": self.level, "reasons": list(self.reasons),
                "rule_version": self.rule_version, "components": dict(self.components)}


@dataclass(frozen=True)
class SLAResult:
    deadline: datetime
    elapsed_minutes: float
    remaining_minutes: float
    consumed_percent: float
    time_pressure_score: float
    breached: bool
    breached_minutes: float
    reasons: tuple[str, ...]
    rule_version: str

    def as_dict(self) -> dict:
        return {**vars(self), "reasons": list(self.reasons)}


@dataclass(frozen=True)
class RoutingInput:
    category: str
    primary_department: str
    primary_available: bool
    primary_load_percent: float = 0.0
    backup_department: str | None = None
    backup_available: bool = False


@dataclass(frozen=True)
class RoutingResult:
    department: str
    fallback_used: bool
    reasons: tuple[str, ...]
    rule_version: str

