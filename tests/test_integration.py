from datetime import datetime, timedelta, timezone

from escalation import calculate_escalation
from models import EscalationInput, PriorityInput, RoutingInput, SLAInput
from priority import calculate_priority
from routing import route_department
from simulator import simulate_wait


def test_non_negotiable_low_priority_near_deadline_escalates():
    priority = calculate_priority(PriorityInput(10, 10, 10, 10, 10, 10, 10))
    escalation = calculate_escalation(EscalationInput(96, priority.score, 4))
    assert priority.level == "LOW"
    assert escalation.level == "L1"
    assert priority.score == 10


def test_non_negotiable_new_critical_remains_normal_escalation():
    priority = calculate_priority(PriorityInput(100, 100, 100, 100, 100, 100, 100))
    escalation = calculate_escalation(EscalationInput(2, priority.score, 98))
    assert priority.level == "CRITICAL"
    assert escalation.level == "NORMAL"


def test_simulator_advances_clock_without_mutating_input():
    start = datetime(2026, 8, 27, 9, tzinfo=timezone.utc)
    original = SLAInput(start, 120, start + timedelta(minutes=80))
    result = simulate_wait(original, 20, 30)
    assert original.now == start + timedelta(minutes=80)
    assert result.simulated_sla.consumed_percent > result.current_sla.consumed_percent
    assert result.score_delta > 0
    assert result.rule_version == "simulator-1.0"


def test_routing_primary_backup_and_central_queue():
    primary = route_department(RoutingInput("PAYMENT", "PAYMENTS", True, 70, "FINANCE", True))
    backup = route_department(RoutingInput("PAYMENT", "PAYMENTS", False, 70, "FINANCE", True))
    central = route_department(RoutingInput("PAYMENT", "PAYMENTS", False, 70, "FINANCE", False))
    assert (primary.department, backup.department, central.department) == ("PAYMENTS", "FINANCE", "CENTRAL_QUEUE")

