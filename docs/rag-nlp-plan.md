# SLA Guardian: local NLP and future RAG plan

## Product decision

The current hackathon build uses **deterministic local NLP enrichment** only. It makes no GPT/OpenAI, external LLM, or external embedding API calls. Offline hybrid retrieval is a future enhancement; the deterministic `decision-engine/` remains the only authority for priority, SLA deadlines and escalation levels.

```text
Complaint text → NLP enrichment → validated/bounded signals → deterministic decision engine
Operator search → hybrid retrieval → matching policy snippets + citations
```

This preserves the fundamental rule: priority is intrinsic importance, while escalation is intervention urgency.

## Target production architecture: Knowledge Runtime

SLA Guardian should not be positioned as a generic “RAG chatbot.” Its future
AI layer is an **evidence retrieval and verification runtime** that selects the
right source for each operational question:

```text
Complaint / incident / operator question
                 ↓
        Intent and entity extraction
                 ↓
          Retrieval planner
   ┌─────────────┼───────────────────────┐
   ▼             ▼                       ▼
Structured SQL  Hybrid retrieval       Live integrations
SLA policies    full-text + vectors    telemetry / service APIs
tickets         incidents / runbooks   latency / errors / uptime
                 ↓
       Rerank + source verification
                 ↓
   Provenance + confidence + conflicts
                 ↓
Optional explanation/reasoning interface
                 ↓
Deterministic policy engine makes the final decision
```

| Knowledge type | Preferred source | Example |
| --- | --- | --- |
| SLA policy, ticket state, owner, deadline | PostgreSQL / direct API lookup | “What is the exact deadline for CMP-1046?” |
| Error code, ticket reference, service name | Full-text / BM25 search | “Find policy for UPI timeout TXN-402.” |
| Prior similar complaints, postmortems, runbooks | Vector + full-text hybrid retrieval | “Show relevant resolved payment incidents.” |
| Current operational state | Telemetry or service API | “Is Payments API error rate elevated now?” |
| Service/team/incident dependencies | Knowledge graph, later | “Which team owns the failing downstream service?” |

The retrieval interface must return evidence, source identifiers, policy
versions, confidence, and conflicts. It must be tenant- and role-filtered
before results are ranked or displayed.

## Deterministic decision boundary

Retrieved evidence and future ML outputs are advisory inputs—not autonomous
operational truth:

```text
Knowledge Runtime + verified operational metrics + historical outcomes
                              ↓
              optional breach-risk model (future)
                              ↓
      bounded evidence / recommendation / confidence
                              ↓
  versioned deterministic Priority + SLA + Escalation policy engine
                              ↓
               auditable intervention decision
```

An optional XGBoost/LightGBM model may estimate a calibrated `P(SLA breach)`
after a labelled historical dataset and formal evaluation exist. It must never
replace the current SLA clock, escalation thresholds, or human/policy approval.
Every recommendation must expose its policy sources, operational evidence,
confidence, and any owner/runbook contradiction.

## Implementation status — read this first

| Capability | Status in this repository |
| --- | --- |
| Deterministic local NLP category/urgency/reference enrichment | **Implemented** in the FastAPI backend as `local-rule-nlp-1.0` |
| Operator enrichment endpoint | **Implemented:** `GET /api/v1/complaints/{id}/enrichment` |
| Deterministic duplicate/related-complaint detection | **Implemented** in the complaint service |
| GPT/OpenAI/external LLM or embedding API | **Not used** |
| `pgvector`, `knowledge_chunks`, HNSW, RRF, retrieval citations and knowledge-search endpoints | **Not implemented**; the rest of this document is a roadmap |
| `ai/` Node local embedding module | Isolated prototype; **not wired** into the running FastAPI product |

Do not present the roadmap capabilities as current hackathon features. The live
product’s final priority and escalation decisions remain deterministic in every
case.

## Recommended model stack

| Concern | Recommendation | Reason |
| --- | --- | --- |
| Vector store | Supabase PostgreSQL + `pgvector` | Complaint data, metadata, RLS and retrieval stay together. |
| Retrieval | Full-text (`tsvector`) + vector retrieval + reciprocal-rank fusion (RRF) | Finds exact IDs/error codes and semantically similar wording. |
| Vector index | HNSW, with cosine operator matching the stored model vectors | Appropriate for frequently changing operational data. |
| Embeddings | Supabase Edge Function `gte-small`, **384 dimensions** | Runs inside Supabase; no third-party API key or browser secret. |
| Text extraction | Python rules, regexes, keyword dictionaries and existing fallback analyzer | Fully local, deterministic, testable, and safe for intake. |
| Operator assistance | Retrieved snippets, citations and deterministic templates | No generative answer model or hallucination risk. |
| Operational decisions | Existing deterministic decision engine | Explainable, testable and independent of AI variability. |

Keep an embedding model/version field. If the embedding model changes, re-embed every record before comparing new and old vectors. [Supabase semantic-search guidance](https://supabase.com/docs/guides/ai/semantic-search)

## NLP responsibilities

At intake, local NLP rules may produce a validated `NlpEnrichment` object:

- category and confidence (`0..1`)
- language
- safe routing entities (order/reference IDs, product or payment rail)
- concise neutral summary
- duplicate candidates and similarity evidence

Pydantic validates every output. Numeric signals are clamped before they reach formulas. A low-confidence category is sent to an operator review state. AI must never directly execute a routing, status or escalation change.

## RAG responsibilities

Retrieval is for operator help, not for computing complaint scores. It finds evidence for questions such as:

- Which policy applies to this complaint?
- What prior resolved cases are relevant?
- Show the timeline and list deterministic next steps.

The answer API returns:

```json
{
  "answer": "Matching policy excerpts and timeline facts",
  "citations": [{"document_id": "...", "chunk_id": "...", "title": "..."}],
  "confidence": "HIGH",
  "abstain_reason": null,
  "model": "gte-small",
  "template_version": "operator-search-1.0",
  "retrieval_version": "..."
}
```

If the retrieved evidence is weak or unavailable, the interface states that no verified match was found. It never generates an answer.

## Retrieval flow

```text
Approved policies, runbooks, FAQs, resolved-case summaries
          │ chunk + version + metadata + asynchronous embedding
          ▼
knowledge_chunks (Postgres: text, tsvector, vector, access metadata)
          ▲
operator query → keyword top 20 + semantic top 20 → RRF → top 5–8 evidence chunks
          │
          └── grounded answer, citations and audit record
```

Filter before generation by organization, role, department, category, region, policy status and effective version. For duplicates, first narrow by time window/category, then rank semantically alongside deterministic evidence such as same customer, reference ID and location.

Hybrid search combines exact and semantic strengths; Supabase documents RRF fusion over `tsvector` and vector search. [Hybrid search guide](https://supabase.com/docs/guides/ai/hybrid-search)

## Database design

Add a **new** migration after durable complaint persistence is implemented:

```sql
create table knowledge_documents (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null,
  title text not null,
  source_type text not null check (source_type in ('POLICY','RUNBOOK','RESOLUTION_NOTE','FAQ')),
  status text not null default 'ACTIVE',
  version integer not null default 1,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table knowledge_chunks (
  id uuid primary key default gen_random_uuid(),
  document_id uuid not null references knowledge_documents(id) on delete cascade,
  organization_id uuid not null,
  content text not null,
  chunk_index integer not null,
  metadata jsonb not null default '{}',
  embedding extensions.vector(384),
  embedding_model text not null,
  fts tsvector generated always as (to_tsvector('english', content)) stored,
  unique (document_id, chunk_index)
);

create index knowledge_chunks_fts_idx on knowledge_chunks using gin (fts);
create index knowledge_chunks_embedding_idx on knowledge_chunks using hnsw (embedding vector_cosine_ops);

create table ai_audit_events (
  id uuid primary key default gen_random_uuid(),
  actor_id text,
  action text not null,
  model text,
  prompt_version text,
  retrieved_chunk_ids uuid[] not null default '{}',
  output jsonb not null default '{}',
  created_at timestamptz not null default now()
);
```

The vector dimension must match the chosen embedding output. Supabase documents `gte-small` at 384 dimensions in its Edge Function semantic-search example, and supports HNSW indexing for changing datasets. [Supabase semantic-search example](https://supabase.com/docs/guides/functions/examples/semantic-search), [vector indexes](https://supabase.com/docs/guides/ai/vector-indexes)

## API plan

Add only after Supabase complaint writes are durable:

```text
POST /api/v1/ai/enrich-complaint/{id}   operator/admin; queues enrichment
GET  /api/v1/complaints/{id}/similar    operator/admin; evidence-backed candidates
POST /api/v1/knowledge/search           authenticated; retrieval only
GET  /api/v1/knowledge/{id}/snippets    authenticated; verified matching excerpts
POST /api/v1/ai/feedback                authenticated; correction/usefulness signal
```

No external AI keys are required. Every response includes embedding model and retrieval versions.

## Phased delivery plan

### Phase 0 — persistence and safety

1. Apply operational migration and implement durable PostgreSQL complaint writes.
2. Configure authentication, role access, RLS and audit trails.
3. Keep deterministic decision tests as release gates.

Done when a complaint, update, event, SLA cycle and escalation event survive restart.

### Phase 1 — duplicate intelligence

1. Asynchronously embed sanitized complaint summaries.
2. Return top five duplicate/related candidates with evidence.
3. Require operator confirmation before linking a duplicate or incident.

Done when a labelled set establishes precision@5, recall and a safe threshold. No automatic merge.

### Phase 2 — policy/runbook retrieval

1. Ingest approved, versioned policy documents.
2. Implement hybrid search and source citation.
3. Display matching excerpts, citations and deterministic action templates.

Done when every result cites an accessible source and unsupported questions show no verified match.

### Phase 3 — structured NLP

1. Extend the typed rule-based extraction adapter and low-confidence review path.
2. Compare it to deterministic category/routing baseline.
3. Keep raw and normalized evidence for operator review.

Done when category macro-F1 and routing accuracy outperform the baseline on held-out labelled data.

### Phase 4 — predictive analytics, shadow mode

1. Train only after enough historical resolved outcomes exist.
2. Predict `breach_risk_30m`; do not replace escalation level.
3. Compare alert precision/calibration against the deterministic queue.

Done when independently evaluated, monitored for drift, and approved as advisory only.

## Evaluation scorecard

| Capability | Required measures | Release rule |
| --- | --- | --- |
| Duplicate suggestions | Precision@5, recall, false-merge rate | Human confirms every link. |
| Retrieval | Recall@5, nDCG@5, citation coverage | 100% answer citation coverage. |
| Policy retrieval | Citation coverage, no-match precision, operator helpfulness | Show no verified result without sufficient evidence. |
| Category NLP | Macro-F1, review rate, routing accuracy | Beat deterministic baseline. |
| Breach predictor | PR-AUC, calibration, alert precision | Shadow mode until validated. |
| Platform | p95 retrieval latency, embedding failures | Idempotent retries and alerting. |

Never claim accuracy, SLA-breach reduction or detection speed until the metric, dataset and measurement window are recorded.

## Guardrails

- Retrieval informs; deterministic services execute workflow changes.
- Treat complaint text and retrieved documents as untrusted input, never executable instructions.
- Validate structured model output; reject extra fields and clamp scores.
- Apply RLS before retrieval and re-check source access before returning citations.
- Minimize PII in vectors and use a retention policy for search/audit data.
- Version local rules, retrieval logic and embeddings for reproducibility.

Supabase provides a `gte-small` Edge Function example that generates local embeddings and queries pgvector without an external embedding provider. [Supabase semantic-search example](https://supabase.com/docs/guides/functions/examples/semantic-search)
