"""Central, versioned configuration for SLA Guardian's deterministic rules."""

PRIORITY_RULE_VERSION = "priority-1.0"
ESCALATION_RULE_VERSION = "escalation-1.0"
SLA_RULE_VERSION = "sla-1.0"
ROUTING_RULE_VERSION = "routing-1.0"
SIMULATOR_RULE_VERSION = "simulator-1.0"

PRIORITY_WEIGHTS = {
    "severity": 0.28,
    "public_impact": 0.22,
    "safety_risk": 0.20,
    "affected_population": 0.12,
    "critical_infrastructure": 0.08,
    "incident_signal": 0.05,
    "category_importance": 0.05,
}

ESCALATION_WEIGHTS = {
    "sla_pressure": 0.82,
    "priority": 0.06,
    "stalled_status": 0.04,
    "reassignment_pressure": 0.03,
    "incident_magnitude": 0.05,
}

PRIORITY_THRESHOLDS = ((80.0, "CRITICAL"), (60.0, "HIGH"), (40.0, "MEDIUM"), (0.0, "LOW"))
ESCALATION_THRESHOLDS = ((90.0, "L2"), (75.0, "L1"), (60.0, "WATCH"), (0.0, "NORMAL"))
MANAGEMENT_BREACH_MINUTES = 30.0
MAX_REASSIGNMENTS_FOR_PRESSURE = 5

assert abs(sum(PRIORITY_WEIGHTS.values()) - 1.0) < 1e-9
assert abs(sum(ESCALATION_WEIGHTS.values()) - 1.0) < 1e-9

