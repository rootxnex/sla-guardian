"""Small deterministic routing helper; persistence and capacity remain backend-owned."""

from config import ROUTING_RULE_VERSION
from models import RoutingInput, RoutingResult, validate_score


def route_department(data: RoutingInput) -> RoutingResult:
    validate_score("primary_load_percent", data.primary_load_percent)
    if data.primary_available and data.primary_load_percent < 100:
        return RoutingResult(data.primary_department, False, (f"Primary route for {data.category}",), ROUTING_RULE_VERSION)
    if data.backup_department and data.backup_available:
        return RoutingResult(data.backup_department, True, (f"{data.primary_department} unavailable or full", "Selected available backup"), ROUTING_RULE_VERSION)
    return RoutingResult("CENTRAL_QUEUE", True, ("No configured department is available", "Manual triage required"), ROUTING_RULE_VERSION)

