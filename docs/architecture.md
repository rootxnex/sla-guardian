# SLA Guardian architecture

SLA Guardian uses a hybrid architecture: AI extracts bounded semantic signals while deterministic code owns consequential operational decisions.

```text
Complaint text and structured fields
              ↓
Semantic analyzer / backend validation
              ↓
     bounded 0–100 signals
              ↓
┌─────────────────────────────────────┐
│ Standalone deterministic engine     │
│ Priority ───────────────┐           │
│ SLA clock ──────────────┼→ Escalate │
│ Routing                 │           │
│ Counterfactual simulator│           │
└─────────────────────────────────────┘
              ↓
Backend persistence, events and API
              ↓
Separate WORK NEXT and ACT NOW queues
```

## Operator presentation flow

The frontend intentionally presents operational decisions in this order:

```text
KPI strip (open / at risk / breached / critical / compliance)
        ↓
Priority-vs-escalation invariant
        ↓
SLA breach-horizon radar + Guardian Intelligence recommendation
        ↓
Priority Queue (business importance) + SLA Health (time pressure)
        ↓
Complaint inspector with evidence, lifecycle and actions
```

The breach-horizon radar is ranked by remaining SLA time and escalation risk.
The Priority Queue is ranked by intrinsic priority score. They must not be
merged or represented as a single “urgency” score.

The complaint inspector receives its data from `GET /api/v1/complaints/{id}`.
It renders authoritative backend fields only; local NLP enrichment is advisory
and cannot overwrite the deterministic priority or escalation result.

## Ownership boundaries

| Area | Responsibility |
|---|---|
| `frontend/` | Presentation and user interaction |
| `backend/` | Canonical state, persistence, lifecycle and HTTP contracts |
| `ai/` | Category, summary and bounded semantic-signal extraction |
| `decision-engine/` | Pure/versioned decision rules and simulation |
| `tests/` | Unit, boundary and cross-engine validation |

The engine requires no secrets, network, database, web framework or external model. Backend integration translates validated domain objects into immutable engine contracts and persists returned results and rule versions.

## Module map

```text
decision-engine/
├── config.py             # Weights, thresholds and versions
├── models.py             # Immutable contracts and validation
├── priority.py           # Intrinsic importance only
├── sla.py                # Injected-clock SLA calculations
├── escalation.py         # Intervention urgency only
├── routing.py            # Availability/capacity fallback
├── simulator.py          # Read-only counterfactual
└── requirements-dev.txt  # Test dependency only
```

## Integration sequence

1. Validate backend fields and bound AI-derived values.
2. Call `calculate_priority` using intrinsic signals.
3. Call `calculate_sla` with an explicit timezone-aware `now`.
4. Pass returned SLA values and priority score to `calculate_escalation`.
5. Persist scores, levels, reasons, components and rule versions.
6. Display priority and escalation in separate queues.

For simulation, reconstruct `SLAInput` from canonical state and call `simulate_wait`. Do not persist the hypothetical clock or output.

`backend/app/adapters/decisions.py` is the single operational integration path into these contracts. Duplicate intelligence uses a deterministic offline similarity fallback: same-customer matches are linked as duplicates, while related reports from different customers form incidents. A hosted embedding implementation can replace the adapter without changing API routes.

## Reliability controls

- Strict ranges reject malformed raw inputs.
- AI/external values use an explicit bounding adapter.
- Time is injected for deterministic, timezone-safe testing.
- Thresholds and weights are centralized.
- Results carry versions for audit and reproducibility.
- Breaches trigger deterministic L2/L3 overrides.
- Immutable simulation cannot mutate live state.
- Routing falls back to a backup and then central queue.
- The application lifespan evaluator refreshes unresolved escalation risk at a configured interval.
- Escalation events are unique per complaint, SLA cycle and level.
- The complaint-detail contract exposes category source, department/routing,
  separate decision reasons, SLA cycle/policy version, reopen count,
  duplicate/related signals and event history for operator audit.

## Continuous integration

`.github/workflows/decision-engine-ci.yml` runs on relevant pushes, pull requests and manual dispatch. It uses read-only repository permissions, compiles the engine and executes the suite on Python 3.11, 3.12 and 3.13. Obsolete concurrent runs are cancelled.
