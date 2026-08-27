import pytest

from models import PriorityInput, bound_external_signal
from priority import calculate_priority


@pytest.mark.parametrize(("value", "expected"), [(0, "LOW"), (39.99, "LOW"), (40, "MEDIUM"),
                                                   (59.99, "MEDIUM"), (60, "HIGH"),
                                                   (79.99, "HIGH"), (80, "CRITICAL"), (100, "CRITICAL")])
def test_priority_boundaries_when_all_signals_equal(value, expected):
    result = calculate_priority(PriorityInput(value, value, value, value, value, value, value))
    assert result.score == value
    assert result.level == expected


def test_priority_is_deterministic_and_explainable():
    data = PriorityInput(85, 70, safety_risk=90, affected_population=60, critical_infrastructure=40)
    first = calculate_priority(data)
    assert first == calculate_priority(data)
    assert first.reasons and first.rule_version == "priority-1.0"
    assert round(sum(first.components.values()), 2) == first.score


@pytest.mark.parametrize("bad", [-1, 101, float("nan"), float("inf"), "80", None, True])
def test_priority_rejects_invalid_inputs(bad):
    with pytest.raises(ValueError):
        PriorityInput(bad, 20)


def test_external_ai_signal_is_explicitly_bounded_before_use():
    assert bound_external_signal(140) == 100
    assert bound_external_signal(-9) == 0
    assert bound_external_signal("untrusted", default=20) == 20

