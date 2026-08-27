from datetime import datetime, timedelta, timezone

from app.engine import escalation, priority, sla_state
from app.models import Level


def test_low_priority_near_sla_escalates():
    score, level, _ = priority(Level.LOW, Level.LOW, Level.LOW)
    risk, escalation_level, _ = escalation(score, 96, False, True, 40)
    assert score < 40 and level == Level.LOW
    assert risk >= 75 and escalation_level == "ESCALATE L1"


def test_new_critical_is_high_priority_but_normal_escalation():
    score, level, _ = priority(Level.CRITICAL, Level.HIGH, Level.HIGH)
    risk, escalation_level, _ = escalation(score, 2, False, True, 20)
    assert score >= 80 and level == Level.CRITICAL
    assert risk < 60 and escalation_level == "NORMAL"


def test_sla_clock_is_injected_and_deterministic():
    start = datetime(2026, 8, 27, 4, 30, tzinfo=timezone.utc)
    state = sla_state(start, 120, start + timedelta(minutes=90))
    assert state["consumed_percent"] == 75
    assert state["remaining_minutes"] == 30


def test_breach_override():
    risk, level, _ = escalation(25, 101, False, True, 0, breached_minutes=2)
    assert risk >= 90 and level == "ESCALATE L2"


def test_thirty_minute_breach_is_management_escalation():
    risk, level, _ = escalation(25, 120, False, True, 0, breached_minutes=30)
    assert risk == 100 and level == "L3 MANAGEMENT"

