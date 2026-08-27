from app.adapters.decisions import decision_adapter
from app.models import Level


def test_escalation_reason_uses_actual_remaining_minutes_not_percentage_points():
    _, _, reasons, _ = decision_adapter.escalation(25, 98, False, True, 0, time_remaining_minutes=28)
    assert "Only 28.0 minutes remaining" in reasons
