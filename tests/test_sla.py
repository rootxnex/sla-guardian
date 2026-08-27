from datetime import datetime, timedelta, timezone

import pytest

from models import SLAInput
from sla import calculate_sla

START = datetime(2026, 8, 27, 9, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize(("consumed", "pressure", "breached"), [
    (0, 0, False), (50, 25, False), (80, 64, False), (95, 90.25, False),
    (100, 100, False), (110, 100, True),
])
def test_sla_boundaries(consumed, pressure, breached):
    result = calculate_sla(SLAInput(START, 100, START + timedelta(minutes=consumed)))
    assert result.consumed_percent == consumed
    assert result.time_pressure_score == pressure
    assert result.breached is breached


def test_exact_deadline_has_zero_remaining_and_is_not_yet_breached():
    result = calculate_sla(SLAInput(START, 60, START + timedelta(minutes=60)))
    assert result.remaining_minutes == 0 and result.breached is False


def test_time_before_start_fails_safe_at_zero_elapsed():
    result = calculate_sla(SLAInput(START, 60, START - timedelta(minutes=5)))
    assert result.elapsed_minutes == 0 and result.consumed_percent == 0


def test_sla_rejects_invalid_duration_and_naive_times():
    with pytest.raises(ValueError):
        SLAInput(START, 0, START)
    with pytest.raises(ValueError):
        SLAInput(datetime(2026, 1, 1), 60, datetime(2026, 1, 1))

