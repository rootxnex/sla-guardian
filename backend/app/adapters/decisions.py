from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys
from typing import Protocol

from ..models import Category, Level

ENGINE_ROOT = Path(__file__).resolve().parents[3] / "decision-engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from escalation import calculate_escalation  # type: ignore  # noqa: E402
from models import EscalationInput, PriorityInput, RoutingInput, SLAInput  # type: ignore  # noqa: E402
from priority import calculate_priority  # type: ignore  # noqa: E402
from routing import route_department  # type: ignore  # noqa: E402
from sla import calculate_sla  # type: ignore  # noqa: E402


class DecisionAdapter(Protocol):
    def priority(self, severity: Level, impact: Level, urgency: Level): ...
    def sla(self, started_at, duration_minutes: int, now): ...
    def escalation(self, priority_score: int, consumed_percent: float, reopened: bool, available: bool, queue_stress: float, breached_minutes: float = 0): ...


LEVEL_SCORE = {Level.LOW: 25.0, Level.MEDIUM: 50.0, Level.HIGH: 75.0, Level.CRITICAL: 100.0}
CATEGORY_IMPORTANCE = {Category.PAYMENT: 90.0, Category.ACCOUNT: 90.0, Category.TECHNICAL: 75.0,
    Category.REFUND: 60.0, Category.PRODUCT: 50.0, Category.DELIVERY: 40.0, Category.OTHER: 30.0}


class StandaloneDecisionAdapter:
    """Maps backend domain inputs to Member 4's versioned pure engine."""

    rule_version = "decision-engine-1.0"

    def priority(self, severity: Level, impact: Level, urgency: Level, *, category: Category = Category.OTHER,
                 incident_signal: float = 0.0):
        result = calculate_priority(PriorityInput(severity=LEVEL_SCORE[severity], public_impact=LEVEL_SCORE[impact],
            safety_risk=LEVEL_SCORE[urgency], affected_population=LEVEL_SCORE[impact],
            critical_infrastructure=CATEGORY_IMPORTANCE[category] if category in {Category.PAYMENT, Category.ACCOUNT, Category.TECHNICAL} else 0,
            incident_signal=incident_signal, category_importance=CATEGORY_IMPORTANCE[category]))
        return round(result.score), Level(result.level), list(result.reasons), result

    def sla(self, started_at: datetime, duration_minutes: int, now: datetime):
        result = calculate_sla(SLAInput(started_at, duration_minutes, now))
        return {"deadline": result.deadline, "consumed_percent": result.consumed_percent,
            "remaining_minutes": result.remaining_minutes, "time_pressure": result.time_pressure_score,
            "breached_minutes": result.breached_minutes, "rule_version": result.rule_version}

    def escalation(self, priority_score: int, consumed_percent: float, reopened: bool, available: bool,
                   queue_stress: float, breached_minutes: float = 0, *, stalled: bool = False,
                   reassignment_count: int = 0, incident_magnitude: float = 0.0,
                   time_remaining_minutes: float | None = None):
        result = calculate_escalation(EscalationInput(consumed_percent, priority_score,
            time_remaining_minutes if time_remaining_minutes is not None else (-breached_minutes if breached_minutes else max(0.0, 100.0 - consumed_percent)), breached_minutes,
            stalled, reassignment_count, incident_magnitude))
        return result.score, result.level, list(result.reasons), result

    def route(self, category: Category, primary_department: str, primary_available: bool,
              primary_load_percent: float, backup_department: str | None, backup_available: bool):
        return route_department(RoutingInput(category.value, primary_department, primary_available,
            primary_load_percent, backup_department, backup_available))


decision_adapter = StandaloneDecisionAdapter()
