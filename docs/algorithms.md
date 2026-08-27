# Decision methodology

SLA Guardian treats priority and escalation as separate, explainable decisions:

- **Priority** measures intrinsic importance: “What should be worked first?”
- **Escalation** measures intervention urgency: “What needs attention now?”

Time, ticket age, SLA consumption and time remaining never enter the priority formula. Escalation receives the completed priority score as one small, bounded input but cannot modify it. The implementation lives in [`decision-engine/`](../decision-engine/README.md); rules are deterministic, centrally configured and versioned.

## Contracts

```python
calculate_priority(PriorityInput(...)) -> DecisionResult
calculate_sla(SLAInput(...)) -> SLAResult
calculate_escalation(EscalationInput(...)) -> DecisionResult
route_department(RoutingInput(...)) -> RoutingResult
simulate_wait(SLAInput(...), priority_score, wait_minutes) -> SimulationResult
```

Each decision contains its score, level, human-readable reasons, weighted components and rule version. Core numeric inputs are finite and range-validated. Untrusted AI-derived values must pass through `bound_external_signal` before entering a formula.

## Priority v1.0

All inputs use a `0–100` scale.

| Intrinsic signal | Weight |
|---|---:|
| Severity | 28% |
| Public/citizen impact | 22% |
| Safety risk | 20% |
| Affected population | 12% |
| Critical infrastructure | 8% |
| Duplicate/incident signal | 5% |
| Category importance | 5% |

```text
P = 0.28S + 0.22I + 0.20R + 0.12A + 0.08C + 0.05D + 0.05K
```

| Score | Level |
|---:|---|
| `0–<40` | LOW |
| `40–<60` | MEDIUM |
| `60–<80` | HIGH |
| `80–100` | CRITICAL |

## SLA v1.0

```text
consumed_percent = 100 × elapsed_minutes / duration_minutes
time_pressure = 100 × min(1, consumed_fraction²)
```

The nonlinear curve keeps early pressure modest and rises sharply near the deadline. Consumption can exceed 100% so overdue duration remains observable; pressure is capped at 100. The exact deadline has zero remaining time and becomes breached only after the clock moves beyond it.

This is an operational risk index, not a calibrated breach probability.

## Escalation v1.0

| Intervention signal | Weight |
|---|---:|
| SLA pressure | 82% |
| Existing priority score | 6% |
| Stalled status | 4% |
| Reassignment pressure | 3% |
| Incident magnitude | 5% |

Reassignment pressure reaches 100 after five reassignments. Other inputs use `0–100`.

```text
E = 0.82T + 0.06P + 0.04S + 0.03R + 0.05I
```

| Score or override | Level |
|---|---|
| `0–<60` | NORMAL |
| `60–<75` | WATCH |
| `75–<90` | L1 |
| `90–100` | L2 |
| Any SLA breach | At least L2 |
| Breached for 30+ minutes | L3 |

## Required independence proof

| Case | Priority | SLA consumed | Escalation | Meaning |
|---|---:|---:|---:|---|
| Low intrinsic signals | `10/LOW` | 96% | `76.17/L1` | Low importance, but intervene now |
| Critical intrinsic signals | `100/CRITICAL` | 2% | `6.03/NORMAL` | Work first, but no SLA escalation yet |

## Counterfactual simulation

`simulate_wait` accepts an immutable SLA input, validated priority score and non-negative wait duration. It calculates current and future SLA/escalation states and returns the delta without persisting or mutating supplied state. Member 2 can adapt its result for `POST /api/v1/complaints/{id}/simulate`.

## Limitations

These weights are prototype policy choices, not learned probabilities or an ITIL standard. Production use requires domain-owner review, historical validation, policy versioning, outcome monitoring and an audit trail.
