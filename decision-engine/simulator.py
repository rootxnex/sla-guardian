"""Read-only counterfactual interface intended for the backend simulate endpoint."""

from dataclasses import dataclass
from datetime import timedelta

from config import SIMULATOR_RULE_VERSION
from escalation import calculate_escalation
from models import DecisionResult, EscalationInput, SLAInput, SLAResult
from sla import calculate_sla


@dataclass(frozen=True)
class SimulationResult:
    current_sla: SLAResult
    simulated_sla: SLAResult
    current_escalation: DecisionResult
    simulated_escalation: DecisionResult
    score_delta: float
    rule_version: str = SIMULATOR_RULE_VERSION

    def as_dict(self) -> dict:
        return {"current": {"sla": self.current_sla.as_dict(), "escalation": self.current_escalation.as_dict()},
                "simulated": {"sla": self.simulated_sla.as_dict(), "escalation": self.simulated_escalation.as_dict()},
                "delta": {"escalation_score": self.score_delta}, "rule_version": self.rule_version}


def _escalation_input(sla: SLAResult, priority_score: float, stalled: bool,
                      reassignment_count: int, incident_magnitude: float) -> EscalationInput:
    return EscalationInput(sla.consumed_percent, priority_score, sla.remaining_minutes,
                           sla.breached_minutes, stalled, reassignment_count, incident_magnitude)


def simulate_wait(sla_input: SLAInput, priority_score: float, wait_minutes: int, *,
                  stalled: bool = False, reassignment_count: int = 0,
                  incident_magnitude: float = 0.0) -> SimulationResult:
    if isinstance(wait_minutes, bool) or not isinstance(wait_minutes, int) or wait_minutes < 0:
        raise ValueError("wait_minutes must be a non-negative integer")
    current_sla = calculate_sla(sla_input)
    future_input = SLAInput(sla_input.started_at, sla_input.duration_minutes,
                            sla_input.now + timedelta(minutes=wait_minutes))
    future_sla = calculate_sla(future_input)
    current_escalation = calculate_escalation(_escalation_input(current_sla, priority_score, stalled, reassignment_count, incident_magnitude))
    future_escalation = calculate_escalation(_escalation_input(future_sla, priority_score, stalled, reassignment_count, incident_magnitude))
    return SimulationResult(current_sla, future_sla, current_escalation, future_escalation,
                            round(future_escalation.score - current_escalation.score, 2))

