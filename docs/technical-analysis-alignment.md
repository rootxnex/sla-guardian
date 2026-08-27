# Technical analysis alignment

This document reconciles the supplied **SLA Guardian Technical & Functional Analysis** with the codebase. It is intended for accurate hackathon demos, judge conversations, and implementation planning.

## Product concepts adopted

The following concepts from the analysis are aligned with the product and are implemented or directly represented in the architecture:

| Analysis concept | SLA Guardian interpretation | Status |
|---|---|---|
| Dual-queue prioritization | Separate **Priority Queue** (intrinsic importance) and **Escalation Queue** (time/intervention urgency) | Implemented |
| Automated routing | Deterministic category-based department selection with backup/fallback routing | Implemented |
| Predictive escalation | Deterministic SLA-pressure escalation before/at breach, refreshed by scheduler | Implemented |
| Incident clustering | Deterministic duplicate/related-complaint relationships; cross-customer reports can form incidents | Implemented |
| SLA monitoring | Deadline, consumed percentage, expiry countdown, breach state, policy version, and preserved cycles | Implemented |
| Role-specific experiences | Customer/citizen, operations operator, and system administrator workspaces | Demo implemented; production auth is a deployment task |
| Fintech, logistics, SaaS use cases | Payment, delivery, account, technical, refund, and product categories map to these domains | Supported use cases |

## Core concept: impact and urgency are independent

The analysis correctly identifies the product's key distinction:

```text
Priority Queue     = impact-driven work ordering
Escalation Queue   = SLA/time-driven intervention ordering
```

The live engine does **not** merge these into one opaque score.

```text
LOW priority + 96% SLA consumed      -> can be L1/L2 escalation
CRITICAL priority + 2% SLA consumed  -> can remain NORMAL escalation
```

This is the primary product claim and is covered by automated tests.

## Challenge-case verification

The following behaviour is verified in `tests/test_hidden_cases.py`; it is also
visible in the operator queues and complaint inspector.

| Challenge case | Expected and implemented behaviour |
|---|---|
| Low priority approaching SLA breach | Priority stays `LOW`; escalation independently reaches an intervention level. |
| High-severity new complaint | Priority is `CRITICAL`; escalation starts `NORMAL` while SLA time remains. |
| Reopened complaint | Reopen count increases; the completed cycle is retained and a new SLA cycle begins. |
| Department unavailable | Unresolved cases reroute to a configured available fallback and receive a timeline event. |
| Duplicate complaint | Original complaint is retained; a `DUPLICATE` relationship and duplicate reference are displayed. |
| Missing category | Local deterministic analysis supplies a validated fallback category and records the source. |
| SLA changed after assignment | Deadline and policy version update; old/new values are retained in an audit event. |
| Already escalated | Repeating evaluation does not create another event for the same complaint, SLA cycle, and level. |

The operator inspector makes these outcomes reviewable with category source,
department/routing reason, distinct priority and escalation explanations, SLA
deadline/remaining time, lifecycle history, reopen count, and relationship
signals.

## Current deterministic decision model

### Priority inputs - 7 weighted signals

| Signal | Weight |
|---|---:|
| Severity | 28% |
| Public/customer impact | 22% |
| Safety risk | 20% |
| Affected population | 12% |
| Critical infrastructure | 8% |
| Incident signal | 5% |
| Category importance | 5% |

Priority levels are `LOW`, `MEDIUM`, `HIGH`, and `CRITICAL` at 0/40/60/80 boundaries.

### Escalation inputs - 5 weighted signals

| Signal | Weight |
|---|---:|
| SLA pressure | 82% |
| Priority contribution | 6% |
| Stalled status | 4% |
| Reassignment pressure | 3% |
| Incident magnitude | 5% |

Escalation levels are `NORMAL`, `WATCH`, `L1`, and `L2` at 0/60/75/90 boundaries. `L3` is reserved by the public API/model for severe policy conditions.

The current implementation therefore should not be described as using fixed **70% / 85% / 95%** escalation thresholds. Its actual configured thresholds are **60 / 75 / 90**.

## Claims that must be described as roadmap, not results

The supplied analysis contains valuable future-direction ideas. The following are **not currently measured or implemented** and must not be presented as achieved production results:

| Analysis claim | Accurate present wording |
|---|---|
| “94%+ clustering accuracy” | “Deterministic text similarity is implemented; accuracy has not yet been benchmarked.” |
| “Incident recognition within 45s” | “Incidents are detected on complaint creation/evaluation; latency SLA is not yet benchmarked.” |
| Semantic vector embeddings / cosine similarity | “A replaceable semantic/embedding adapter is planned; current fallback uses normalized tokens, synonyms, Jaccard similarity, and sequence matching.” |
| GNN-based clustering | “Future research option; not part of the hackathon decision path.” |
| Account tiering, revenue at risk, service dependency | “Proposed future priority signals; not present in the current input contract.” |
| Dynamic skill/load balancing | “Current routing has department availability, capacity metadata, and deterministic backup routing; skill matrix/load optimizer is future work.” |
| 70/85/95 escalation windows | “Future policy variant; current production prototype uses 60/75/90 thresholds.” |
| 96%/94%/91%/88% breach reduction | “Target or example scenario only; no controlled before/after production study exists.” |
| 68% MTTD reduction, 4.2x resolution speed, 45% labor reduction, zero critical breaches | “Hypotheses to evaluate in a pilot; not verified product metrics.” |
| Multi-tenant enterprise workflows | “Architecture direction; current local runtime is a single-tenant prototype.” |

## Production roadmap derived from the analysis

1. **Persistence and identity** - complete Supabase/PostgreSQL repository, Supabase Auth, user profiles, role mapping, and RLS policies.
2. **Ingestion** - add email/webhook/API connectors with idempotency keys and attachment handling.
3. **Knowledge Runtime** - add RBAC-filtered SQL lookups, full-text search, evaluated embeddings, runbooks/postmortems, citations, confidence and contradiction detection; retain deterministic approval thresholds.
4. **Live operational evidence** - integrate telemetry/service APIs for latency, errors, uptime and ownership state rather than asking an AI model to infer them.
5. **Predictive ML** - evaluate a calibrated breach-risk model only after labelled historical outcomes exist; it remains advisory to the deterministic policy engine.
6. **Policy enrichment** - add account tier, financial exposure, service dependency, and organization-specific impact signals only after governance approval.
7. **Routing optimization** - add explicit agent skills, capacity, workload, and on-call schedules.
8. **Measurement** - define baseline windows and compute breach rate, mean-time-to-detect, mean-time-to-resolution, triage effort, false-positive rate, and duplicate-cluster precision/recall.
9. **Pilot evaluation** - report measured results with sample size, period, baseline, and confidence/limitations; never present targets as achieved outcomes.

## Metrics plan

The dashboard can report live operational counts now. Outcome metrics need a baseline and data history before claims are made.

| Metric | Formula | Evidence required |
|---|---|---|
| SLA breach rate | breached complaints / completed complaints | Before/after cohorts or controlled pilot |
| MTTD | incident detection time - first related complaint time | Incident timeline history |
| MTTR | resolution time - complaint/incident start | Resolved lifecycle events |
| Triage effort | manual routing/assignment events per complaint | Event audit log |
| Cluster precision | true related pairs / predicted related pairs | Labeled validation set |
| Cluster recall | predicted related pairs / all true related pairs | Labeled validation set |
| Escalation precision | actionable escalations / all escalations | Human outcome review |

## Recommended pitch language

> “SLA Guardian is an explainable dual-decision complaint platform. It separates business importance from SLA intervention urgency, groups related reports into emerging incidents, reroutes around unavailable departments, and preserves SLA-cycle history. The hackathon prototype uses deterministic, versioned rules; embedding-based clustering and outcome benchmarks are planned pilot enhancements.”
