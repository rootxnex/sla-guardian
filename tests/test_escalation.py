import pytest

from escalation import calculate_escalation
from models import EscalationInput


def escalation(consumed, priority=0, remaining=60, **kwargs):
    return calculate_escalation(EscalationInput(consumed, priority, remaining, **kwargs))


@pytest.mark.parametrize(("consumed", "expected"), [(0, "NORMAL"), (50, "NORMAL"), (80, "NORMAL"),
                                                       (95, "WATCH"), (100, "L2"), (110, "L2")])
def test_sla_consumption_boundaries(consumed, expected):
    remaining = 100 - consumed
    breached = max(0, consumed - 100)
    assert escalation(consumed, remaining=remaining, breached_minutes=breached).level == expected


def test_management_escalation_after_thirty_breached_minutes():
    result = escalation(130, remaining=-30, breached_minutes=30)
    assert result.level == "L3" and result.score == 100


def test_stall_reassignment_and_incident_signals_are_explained():
    result = escalation(70, priority=50, stalled=True, reassignment_count=3, incident_magnitude=80)
    assert any("stalled" in reason for reason in result.reasons)
    assert any("Reassigned" in reason for reason in result.reasons)
    assert result.rule_version == "escalation-1.0"


@pytest.mark.parametrize("kwargs", [
    {"sla_consumed_percent": -1}, {"priority_score": 101}, {"incident_magnitude": -1},
    {"time_remaining_minutes": float("nan")}, {"breached_minutes": -1}, {"reassignment_count": -1},
])
def test_escalation_rejects_invalid_inputs(kwargs):
    values = {"sla_consumed_percent": 50, "priority_score": 30, "time_remaining_minutes": 50}
    values.update(kwargs)
    with pytest.raises(ValueError):
        EscalationInput(**values)
