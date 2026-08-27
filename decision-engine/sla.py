"""Pure SLA clock calculations using an injected, timezone-aware current time."""

from datetime import timedelta

from config import SLA_RULE_VERSION
from models import SLAInput, SLAResult


def calculate_sla(data: SLAInput) -> SLAResult:
    deadline = data.started_at + timedelta(minutes=data.duration_minutes)
    elapsed = max(0.0, (data.now - data.started_at).total_seconds() / 60)
    remaining = (deadline - data.now).total_seconds() / 60
    consumed = 100 * elapsed / data.duration_minutes
    pressure = 100 * min(1.0, (consumed / 100) ** 2)
    breached_minutes = max(0.0, -remaining)
    if breached_minutes:
        reasons = (f"SLA breached by {breached_minutes:.1f} minutes",)
    else:
        reasons = (f"{consumed:.1f}% of SLA consumed", f"{remaining:.1f} minutes remaining")
    return SLAResult(deadline, round(elapsed, 2), round(remaining, 2), round(consumed, 2),
                     round(pressure, 2), remaining < 0, round(breached_minutes, 2), reasons, SLA_RULE_VERSION)

