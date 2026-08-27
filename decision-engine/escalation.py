"""Intervention urgency, calculated independently from intrinsic priority."""

from config import (ESCALATION_RULE_VERSION, ESCALATION_THRESHOLDS,
                    ESCALATION_WEIGHTS, MANAGEMENT_BREACH_MINUTES,
                    MAX_REASSIGNMENTS_FOR_PRESSURE)
from models import DecisionResult, EscalationInput


def calculate_escalation(data: EscalationInput) -> DecisionResult:
    sla_pressure = 100 * min(1.0, (data.sla_consumed_percent / 100) ** 2)
    reassignment_pressure = 100 * min(1.0, data.reassignment_count / MAX_REASSIGNMENTS_FOR_PRESSURE)
    raw = {"sla_pressure": sla_pressure, "priority": data.priority_score,
           "stalled_status": 100.0 if data.stalled else 0.0,
           "reassignment_pressure": reassignment_pressure,
           "incident_magnitude": data.incident_magnitude}
    components = {name: round(value * ESCALATION_WEIGHTS[name], 2) for name, value in raw.items()}
    score = round(min(100.0, sum(components.values())), 2)
    level = next(level for threshold, level in ESCALATION_THRESHOLDS if score >= threshold)

    reasons = [f"{data.sla_consumed_percent:.1f}% of SLA consumed"]
    if data.time_remaining_minutes < 30 and data.time_remaining_minutes >= 0:
        reasons.append(f"Only {data.time_remaining_minutes:.1f} minutes remaining")
    if data.stalled:
        reasons.append("Complaint status is stalled")
    if data.reassignment_count:
        reasons.append(f"Reassigned {data.reassignment_count} time(s)")
    if data.incident_magnitude:
        reasons.append(f"Incident magnitude: {data.incident_magnitude:.0f}/100")

    if data.breached_minutes >= MANAGEMENT_BREACH_MINUTES:
        level, score = "L3", 100.0
        reasons.insert(0, f"SLA breached for {data.breached_minutes:.1f} minutes")
    elif data.sla_consumed_percent >= 100 or data.breached_minutes > 0:
        level, score = "L2", max(90.0, score)
        reasons.insert(0, "SLA is breached")
    return DecisionResult(round(score, 2), level, tuple(reasons), ESCALATION_RULE_VERSION, components)

