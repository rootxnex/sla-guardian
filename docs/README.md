# SLA Guardian documentation

This folder is intentionally small for the hackathon. Start with the product
summary below, then open the document that matches the question.

## Product in one minute

SLA Guardian is an explainable complaint-management command center. It routes
complaints, tracks their SLA, links related reports, and gives operations two
separate queues:

- **Priority** answers: *How intrinsically important is this complaint?*
- **Escalation** answers: *Does this complaint need intervention now because
  continued waiting risks its SLA?*

Those are independent decisions. A low-priority complaint at 96% of its SLA can
be escalated, while a newly created critical complaint can remain at normal
escalation. This is the central product and demo claim.

## Read by audience

| Document | Use it for |
| --- | --- |
| [architecture.md](architecture.md) | System design, modules, data flow, API integration and reliability controls |
| [algorithms.md](algorithms.md) | Explainable formulas, thresholds, examples and decision-engine limitations |
| [technical-analysis-alignment.md](technical-analysis-alignment.md) | Implemented scope, accurate pitch claims, metrics plan and future roadmap |
| [rag-nlp-plan.md](rag-nlp-plan.md) | Current local NLP boundary and future Knowledge Runtime / RAG roadmap |
| [free-hosting.md](free-hosting.md) | Local run, Supabase persistence, Render deployment and free-tier limitations |

## What is implemented in the hackathon build

- Customer, operations operator, and administrator demo workspaces.
- Complaint intake, categorization fallback, deterministic routing, lifecycle
  updates, reopening, SLA cycles, incident/duplicate relationships and timeline
  events.
- Explainable priority, SLA, escalation, routing and read-only simulation.
- Separate Priority Queue and Escalation Center with live SLA expiry countdowns.
- FastAPI `/api/v1` API, validation, role checks, scheduler and PostgreSQL
  runtime persistence through Supabase when `PERSISTENCE_BACKEND=postgres`.
- Local rule-based NLP enrichment only; no GPT/OpenAI or external AI API is used.

## Algorithm inventory: 8 active deterministic mechanisms

| # | Mechanism | Current use |
| ---: | --- | --- |
| 1 | Keyword category classification and enrichment | Infers a category/urgency, extracts safe reference IDs and matched keywords, and returns a neutral summary. |
| 2 | Priority scoring | Weighted intrinsic-importance score from seven bounded signals. |
| 3 | SLA clock and nonlinear time pressure | Calculates deadline, consumed percentage, remaining time and breach state. |
| 4 | Escalation scoring and breach overrides | Weighted intervention-urgency score from SLA pressure and bounded operational signals. |
| 5 | Department routing fallback | Selects the primary team, available backup, or central manual-triage queue. |
| 6 | Duplicate similarity scoring | Normalizes terms, blends Jaccard token overlap with sequence similarity, and adds bounded customer/category/time evidence. |
| 7 | Incident clustering | Creates an emerging incident when at least three related cross-customer reports meet the configured relationship rule. |
| 8 | Read-only what-if simulation | Recalculates future SLA and escalation for a hypothetical wait without changing the live complaint. |

All eight are deterministic and explainable. They are not machine-learned
probabilities. Full weights, thresholds and examples are in
[algorithms.md](algorithms.md).

## AI and RAG implementation status

| Capability | Status |
| --- | --- |
| Local rule-based NLP enrichment (`GET /api/v1/complaints/{id}/enrichment`) | Implemented |
| External GPT/OpenAI/LLM calls | Not used |
| External embedding API | Not used |
| `pgvector`, `knowledge_chunks`, hybrid retrieval/RRF, policy citations | Not implemented; documented future roadmap only |
| Standalone `ai/` Node local-vector prototype | Present for isolated experimentation; not wired into the FastAPI runtime |

## Demo verification

```bash
source .venv/bin/activate
pytest -q
python -m compileall -q backend/app decision-engine
node --check frontend/assets/app.js
uvicorn app.main:app --app-dir backend --reload --port 8010
```

Open `http://127.0.0.1:8010/` and use the role selector.
