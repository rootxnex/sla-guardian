# SLA Guardian

SLA Guardian is an explainable complaint decision-intelligence command center. It independently answers two operational questions:

> **Priority:** What should we work on first?  
> **Escalation:** What requires intervention now?

The prototype includes complaint intake, offline classification fallback, versioned deterministic priority and escalation, separate work/escalation queues, lifecycle and SLA-cycle history, automatic escalation evaluation, department fallback/rerouting, duplicate relationships, emerging incidents, seeded judge scenarios, and a non-mutating counterfactual simulator.

---

## 📁 Repository Structure

```text
team39/
├── frontend/          # Responsive command center (HTML/CSS/JS)
├── backend/app/       # FastAPI, canonical state and API integration
├── decision-engine/   # Pure priority, SLA, escalation and simulation rules
├── docs/              # Architecture and algorithm specifications
├── tests/             # Engine and API hidden-case tests
├── README.md          # Project overview & guidelines
├── .gitignore         # Secret protection & build exclusions
└── .env.example       # Template for required environment variables
```

---

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn app.main:app --app-dir backend --reload
```

Open <http://localhost:8000>. Interactive API docs are at <http://localhost:8000/docs>. No API key or database is needed.

## Test

Run test suites using the following command from the project root or inside `tests/`:

```bash
pytest -q
```

The suite covers the central low-priority/near-breach conflict, new critical complaints, breach overrides, injected clocks, missing category fallback, unavailable department routing, invalid lifecycle transitions, input validation, and counterfactual no-mutation.

It also validates all supplied hidden cases: reopening with preserved SLA cycles, runtime duplicate linkage, cross-customer incident formation, detailed SLA policy changes, and repeated-escalation idempotency.

Decision-engine CI runs this suite on Python 3.11, 3.12 and 3.13 for relevant pushes and pull requests.

## Core API

| Method | Route | Purpose |
|---|---|---|
| POST | `/api/v1/complaints` | Analyze, prioritize, route and start SLA |
| GET | `/api/v1/dashboard` | Separate priority and escalation queues |
| GET | `/api/v1/complaints/{id}` | Canonical complaint and decision trace |
| PATCH | `/api/v1/complaints/{id}/status` | Validated lifecycle transition |
| POST | `/api/v1/complaints/{id}/reopen` | New SLA cycle with preserved history |
| POST | `/api/v1/complaints/{id}/simulate` | Non-mutating what-if analysis |
| PATCH | `/api/v1/departments/{id}/availability` | Exercise fallback routing |

See the complete [product architecture, functions, roles and technology stack](docs/product-architecture.md), the [technical-analysis alignment and roadmap](docs/technical-analysis-alignment.md), the [RAG and NLP implementation plan](docs/rag-nlp-plan.md), the [runtime architecture](docs/architecture.md), [decision methodology](docs/algorithms.md), and the [engine integration guide](decision-engine/README.md).

For a free hackathon/demo deployment, see [free hosting on Render](docs/free-hosting.md).

## 📄 License & Hackathon Compliance
Developed during the hackathon by Team 39. All source code is version-controlled with progressive commit history to verify originality.
## Frontend API layer

`frontend/src/lib/api.js` is the centralized API client. It reads `VITE_API_URL` (with `NEXT_PUBLIC_API_URL` as a migration fallback), URL-encodes complaint IDs, exposes dashboard, complaint, escalation, incident, department, and simulation methods, and trims submitted text before transport. Keep API keys and database credentials out of frontend environment variables.
