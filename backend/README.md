# SLA Guardian backend

FastAPI orchestration and persistence boundary for complaints, departments, timelines, SLA state, priority, escalation and simulation.

## Run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cp backend/.env.example backend/.env
uvicorn app.main:app --app-dir backend --reload
```

OpenAPI: <http://localhost:8000/docs>  
Health: <http://localhost:8000/api/v1/health>

The zero-secret development adapter uses in-memory seeded data. The backend now loads `backend/.env` locally without overriding environment variables provided by your terminal or deployment platform. For Supabase, apply `migrations/001_initial_schema.sql` using the SQL editor or migration tooling and keep the server credential exclusively in the backend environment. The schema includes SLA cycles, relationships, incidents, and idempotent escalation events.

`PERSISTENCE_BACKEND=memory` is the current runnable mode. Do **not** set it to `postgres` until the PostgreSQL write adapter is deployed; otherwise `/api/v1/health` correctly reports that persistence is not ready. This avoids a misleading configuration where credentials exist but complaint writes still only live in process memory.

Unresolved complaints are evaluated automatically every 60 seconds. Configure this with `ENABLE_ESCALATION_SCHEDULER` and `ESCALATION_INTERVAL_SECONDS`.

## API contract

### Create a complaint

```http
POST /api/v1/complaints
Content-Type: application/json
```

```json
{
  "customer_id": "CUST-100",
  "title": "Payment deducted after failed order",
  "description": "₹5000 was deducted but checkout failed.",
  "location": "Pune",
  "category": null,
  "severity": "HIGH",
  "customer_impact": "HIGH",
  "sla_duration_minutes": 240
}
```

Expected status: `201 Created`. The response contains canonical fields plus nested `priority`, `sla`, `escalation`, `department`, and `events`. Missing categories use the analyzer adapter and safely fall back to `OTHER` when no signal matches.

```bash
curl -sS http://localhost:8000/api/v1/complaints \
  -H 'Content-Type: application/json' \
  -d '{"customer_id":"CUST-100","title":"Payment deducted","description":"Money was deducted but checkout failed","severity":"HIGH","customer_impact":"HIGH"}'
```

### List and filter

```http
GET /api/v1/complaints?status=ASSIGNED&category=PAYMENT&search=deducted&limit=20&offset=0
```

```json
{"items": [], "total": 0, "limit": 20, "offset": 0}
```

Available filters: `status`, `category`, `department_id`, `priority_level`, `escalation_level`, and `search`.

### Get and update

```http
GET /api/v1/complaints/{id}
PATCH /api/v1/complaints/{id}
```

```json
{
  "status": "IN_PROGRESS",
  "reason": "Agent accepted complaint",
  "expected_version": 1
}
```

Mutable fields are `title`, `location`, `category`, `status`, `department_id`, and `sla_duration_minutes`. Invalid lifecycle transitions return `409`. A stale `expected_version` also returns `409`. SLA changes update the deadline, increment the policy version and create a timeline event.

### Independently ranked queues

```http
GET /api/v1/priority-queue?limit=50
GET /api/v1/escalation-queue?limit=50
```

Priority ordering is `priority_score DESC, created_at ASC`. Escalation ordering is `escalation_score DESC, created_at ASC`. Resolved and closed complaints are excluded.

### Dashboard

```http
GET /api/v1/dashboard
```

Returns open/critical/at-risk/breached metrics, both queues, and current incidents.

### Read-only simulation

```http
POST /api/v1/simulate
Content-Type: application/json
```

```json
{
  "complaint_id": "CMP-1041",
  "wait_minutes": 30,
  "department_available": false,
  "new_sla_duration_minutes": null,
  "mark_reopened": false,
  "queue_load_percent": 90
}
```

The response contains current state, simulated state, score delta and recommendation. It never changes the stored complaint.

### Relationships, incidents, and escalation evaluation

```http
GET  /api/v1/complaints/{id}/relationships
GET  /api/v1/incidents
POST /api/v1/operations/evaluate-escalations
```

The offline similarity fallback links same-customer/same-category reports as `DUPLICATE`. Similar cross-customer reports remain separate and form an emerging incident after three members. Complaints are never deleted or merged.

Escalation evaluation creates an event only when a complaint reaches a higher actionable level in its current SLA cycle. Repeated evaluation at the same level is idempotent.

### Local NLP enrichment (no external AI API)

```http
GET /api/v1/complaints/{id}/enrichment
```

Operator/admin users can view deterministic category evidence, reference IDs, keyword matches and a neutral summary. It uses the local rule adapter only, never changes priority/escalation, and makes no GPT, external LLM, or embedding API call.

## Errors

Errors are sanitized and machine-readable:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request validation failed",
    "fields": [{"field": "severity", "message": "Input should be ..."}]
  }
}
```

Expected status codes: `400`, `404`, `409`, `413`, and `422`. Unexpected errors are not intentionally exposed by route handlers.

## Architecture

```text
api/routes → services → repository interface → memory/PostgreSQL adapter
                    ↘ analyzer adapter
                    ↘ decision adapter
core → environment settings, errors, middleware
schemas → stable HTTP contracts
```

Priority and escalation remain separate fields, calculations and queue endpoints. The backend calls the standalone `decision-engine/` package; AI does not invent operational scores.

## Database

Apply migrations in order:

```text
backend/migrations/001_initial_schema.sql
```

The migration creates normalized complaints, departments, event timelines, SLA-cycle history, escalation events, incidents, and complaint relationships.

RLS is enabled with no public policies by default. Add deployment-specific policies only after defining authenticated roles. Supabase secret/service credentials must remain server-side.
