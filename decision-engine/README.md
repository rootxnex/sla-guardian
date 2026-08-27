# SLA Guardian deterministic decision engine

This package keeps two questions explicitly separate:

- **Priority:** intrinsic importance—what should be worked first?
- **Escalation:** intervention urgency—what needs attention now?

No SLA, ticket-age, or time-remaining signal enters the priority formula. Escalation may consume the already-computed priority score as a small factor, but never changes it.

## Contracts

```python
calculate_priority(PriorityInput(...)) -> DecisionResult
calculate_sla(SLAInput(...)) -> SLAResult
calculate_escalation(EscalationInput(...)) -> DecisionResult
route_department(RoutingInput(...)) -> RoutingResult
simulate_wait(SLAInput(...), priority_score, wait_minutes) -> SimulationResult
```

Results include score/level, human-readable reasons, weighted components, and a rule version. Inputs are immutable. Raw numeric inputs are strictly validated; call `bound_external_signal` explicitly for untrusted AI-derived values.

## Priority v1.0

| Input (0–100) | Weight |
|---|---:|
| Severity | 28% |
| Public/citizen impact | 22% |
| Safety risk | 20% |
| Affected population | 12% |
| Critical infrastructure | 8% |
| Duplicate/incident signal | 5% |
| Category importance | 5% |

Weighted score thresholds: LOW `<40`, MEDIUM `<60`, HIGH `<80`, CRITICAL otherwise.

## SLA and escalation v1.0

SLA time pressure is nonlinear: `100 × min(1, consumed_fraction²)`. Escalation weights are SLA pressure 82%, priority 6%, stalled status 4%, reassignment pressure 3%, and incident magnitude 5%.

Thresholds: NORMAL `<60`, WATCH `<75`, L1 `<90`, L2 otherwise. A breach always forces at least L2; a breach lasting 30 minutes forces L3.

At 96% consumption, an intrinsically low complaint scores approximately `76/L1`. At 2% consumption, even a `100/CRITICAL` complaint scores approximately `6/NORMAL`. This is intentional.

## Rationale and limitations

Weights are transparent prototype policy, not learned probabilities or an ITIL standard. Scores rank operational signals; they do not predict breach probability. Deployments should validate weights against real outcomes, version every policy change, audit decisions, and review category-specific overrides with domain owners. The simulator is read-only and does not persist hypothetical state.

