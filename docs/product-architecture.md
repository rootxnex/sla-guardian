# SLA Guardian product architecture

## Product purpose

SLA Guardian is an explainable complaint-management platform for customer, citizen, and service complaints. Its central design rule is:

> **Priority is not escalation.**

Priority measures a complaint's intrinsic importance. Escalation measures whether continued waiting now needs intervention because of SLA/time pressure. A low-priority complaint at 96% SLA consumption can therefore be escalated ahead of a new critical complaint at 2% SLA consumption.

## System design

```text
Customer / Operator / Administrator browser
                │
                ▼
Frontend command center (HTML, CSS, JavaScript)
  ├─ role-specific workspace
  ├─ centralized API client
  └─ no secrets in browser
                │ HTTPS / JSON + bearer token
                ▼
FastAPI application (/api/v1)
  ├─ authentication and role checks
  ├─ request validation and error handling
  ├─ complaint service / lifecycle orchestration
  ├─ AI adapter (bounded signals)
  └─ deterministic decision adapter
                │
      ┌─────────┴─────────┐
      ▼                   ▼
Decision engine       Repository boundary
Priority / SLA /      Memory adapter (local demo)
Escalation / routing  PostgreSQL/Supabase schema (deployment)
      │                   │
      └─────────┬─────────┘
                ▼
Complaint events, SLA cycles, duplicate relationships, incidents
```

## Technology stack

| Layer | Technology | Purpose |
|---|---|---|
| Web UI | HTML5, CSS3, vanilla JavaScript | Responsive command center, role workspaces, simulator, secure API calls |
| API | Python 3, FastAPI, Uvicorn | Versioned REST API, validation, OpenAPI documentation |
| Validation | Pydantic | Request bodies, ranges, lifecycle payload validation |
| Decision logic | Pure Python | Deterministic priority, SLA, escalation, routing, simulation |
| AI boundary | Replaceable analyzer adapter | Bounded category/semantic signals; never owns final scores |
| Local persistence | In-memory repository | Zero-credential demo mode |
| Deployment persistence | PostgreSQL / Supabase | Normalized relational schema, RLS, events, indexes |
| Authentication | Bearer-token demo adapter | Customer/operator/admin roles; replace with Supabase Auth or enterprise IdP in production |
| Testing | Pytest, FastAPI TestClient | Engine, API contract, middleware, hidden-case coverage |
| CI | GitHub Actions | Python 3.11–3.13 validation on relevant changes |

The current UI is a FastAPI-served SPA, not a Next.js application. This keeps the local demo a single service. Its centralized endpoint setting is `window.SLA_GUARDIAN_API_URL` in `frontend/assets/config.js`; it is empty for same-origin local use.

## User roles and access

| Role | Product functions | API scope when `AUTH_REQUIRED=true` |
|---|---|---|
| Customer / citizen | Submit complaint; view complaint references created for their account | Create and read only complaints whose `customer_id` matches the authenticated account |
| Operations operator | Triage, queue review, complaint detail, lifecycle updates, incident review, SLA simulation, team visibility | Dashboard, priority/escalation queues, complaints, incidents, departments, simulator |
| System administrator | All operator capability plus governance and configuration | Admin controls such as department availability and manual escalation evaluation; policies and analytics UI |

Demo accounts are intentionally for local demonstrations only. Production must use Supabase Auth or an external identity provider, password hashing, durable sessions, user profiles, ownership mapping, and RLS policies.

## Product functions

### Complaint intake and tracking

- Creates a complaint with customer ID, title, description, location, severity, and impact.
- Uses a bounded classifier fallback to infer category when no category is supplied.
- Routes to a suitable department and records the routing reason.
- Lists and searches complaints; supports status/category/department/priority/escalation filters at API level.
- Shows canonical complaint details, decision reasons, timeline, SLA cycle history, relationships, and department.

### Priority decision

- Uses severity, public/customer impact, safety risk, affected population, critical infrastructure, incident signal, and category importance.
- Produces a deterministic `score`, `level`, `reasons`, and `rule_version`.
- Levels: `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`.
- Does **not** use SLA elapsed time.

### SLA and escalation decision

- Calculates deadline, consumed percentage, remaining time, breach status, and SLA-cycle state.
- Uses SLA pressure, priority, stalled state, reassignment pressure, and incident magnitude.
- Produces deterministic `score`, `level`, `reasons`, and `rule_version`.
- Levels: `NORMAL`, `WATCH`, `L1`, `L2`, `L3`.
- Runs an interval evaluator to refresh unresolved complaints and records idempotent escalation events per complaint/SLA-cycle/level.
- Escalation Center shows a live expiry countdown and breach state.

### Operations workspaces

| Workspace | Function |
|---|---|
| Dashboard | Open/at-risk/breached/SLA-health cards, priority queue, escalation radar, SLA pressure, incident alert |
| Complaints | Searchable inventory with priority, escalation, status, category, department, and SLA data |
| Complaint detail | Explainable priority/escalation reasons, SLA bar, timeline, relationship data, lifecycle actions, simulator |
| Priority queue | Ranks unresolved complaints by intrinsic priority score |
| Escalation Center | Ranks unresolved complaints by escalation risk and displays SLA expiry timing |
| Incidents | Shows emerging related-complaint clusters |
| Teams | Shows department capacity/availability and supports administrator rerouting control |
| SLA policies | Displays versioned deterministic threshold policy |
| Analytics | Shows live operational health calculated from the API's current dataset |

### Duplicate and incident intelligence

- Detects deterministic text similarity through normalized tokens, synonyms, Jaccard similarity, and sequence matching.
- Links same-customer matches as likely duplicates.
- Keeps cross-customer related reports and creates an emerging incident after the configured threshold.
- Never deletes original complaints.

### Lifecycle, change history, and simulation

- Validates legal status transitions.
- Reopening starts a new SLA cycle while preserving previous cycles.
- SLA policy changes retain old/new duration, deadline, and version in the timeline.
- Department unavailability triggers fallback routing.
- The What-If Simulator deep-copies state and never mutates the live complaint.

## API contract summary

| Method | Endpoint | Role |
|---|---|---|
| POST | `/api/v1/auth/login` | Any demo account |
| POST | `/api/v1/complaints` | Customer, operator, admin |
| GET | `/api/v1/complaints` | Customer sees own; operator/admin see operational scope |
| GET | `/api/v1/complaints/{id}` | Customer ownership or operator/admin |
| PATCH | `/api/v1/complaints/{id}` | Operator, admin |
| GET | `/api/v1/dashboard` | Operator, admin |
| GET | `/api/v1/priority-queue` | Operator, admin |
| GET | `/api/v1/escalation-queue` | Operator, admin |
| POST | `/api/v1/simulate` | Operator, admin |
| GET | `/api/v1/incidents` | Operator, admin |
| GET | `/api/v1/departments` | Operator, admin |
| PATCH | `/api/v1/departments/{id}/availability` | Admin |
| POST | `/api/v1/operations/evaluate-escalations` | Admin |

## Data model

The Supabase migration creates:

```text
departments                ownership and availability
sla_policies               policy versions
complaints                 current complaint state and scores
complaint_events           immutable timeline/audit data
complaint_sla_cycles       preserved reopen/SLA cycles
escalation_events          idempotent escalation records
incidents                  emerging/confirmed incident clusters
complaint_incidents        complaint-to-incident membership
complaint_relationships    duplicate/related evidence
```

Important indexes cover unresolved priority, escalation risk, SLA deadline, department/status, category, timeline, and relationships. RLS is enabled; deployment-specific policies remain required before directly exposing database APIs.

## Security and reliability controls

- Pydantic validates request ranges and lengths.
- Request-size middleware rejects oversized payloads.
- CORS uses configured frontend origins.
- Browser code contains no database/service-role secret.
- AI signals are bounded before deterministic formulas consume them.
- No `eval` or `exec` is used.
- Decision outputs are versioned and reasoned for auditability.
- Simulations are read-only.
- `AUTH_REQUIRED=true` requires bearer tokens; do not use demo accounts as production credentials.

## Deployment status and next steps

The local demo starts with the memory repository, so its data resets on restart. The PostgreSQL/Supabase schema is ready in `backend/migrations/001_initial_schema.sql`. For durable deployment:

1. Run the migration in Supabase SQL Editor.
2. Implement/enable the PostgreSQL repository adapter behind the existing repository boundary.
3. Move identity to Supabase Auth and add profile/role/ownership tables plus RLS policies.
4. Set `AUTH_REQUIRED=true`, restrictive `FRONTEND_ORIGINS`, and production environment values.
5. Deploy FastAPI as a web service; use `/api/v1/health` for health checks.

For the detailed distinction between implemented capabilities and future semantic-NLP, multi-tenant, and outcome-measurement concepts, see [technical-analysis-alignment.md](technical-analysis-alignment.md).

## Verification

```bash
source .venv/bin/activate
pytest -q
python -m compileall -q backend/app decision-engine
node --check frontend/assets/app.js
```

See also [architecture.md](architecture.md), [algorithms.md](algorithms.md), and [backend README](../backend/README.md).
