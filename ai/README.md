# SLA Guardian AI module

This dependency-free Node.js module emits validated, structured NLP signals only. It does not calculate priority, SLA deadlines, breaches, or escalation levels.

## Run tests

```powershell
node --test ai/tests/*.test.js
```

## Backend contract

Import `createAIService` from `ai` and call `analyzeComplaint(complaint, existingComplaints)`.
Every complaint must contain `complaint_id`, `title`, and `description` strings; `location` and `category` are optional. The return value is:

```js
{
  classification: { category, confidence, reason, requires_review },
  department_recommendation: { department, confidence, reason },
  duplicate_candidates: [{ complaint_id, similarity, reason }],
  possible_incident: null
}
```

Use `findPossibleIncidents(complaints, classifications)` in a batch job to obtain possible emerging issue clusters. These are recommendations only; never merge complaints automatically.

## Configuration and providers

Defaults live in `config/categories.js`; applications can inject category lists, keyword rules, departments, thresholds, an embedding service, or a provider classifier via `createAIService(options)`. An external provider must expose `classify(complaint, { categories })` and return an object (or JSON string) matching `ClassificationResult`. Invalid output, a missing provider, errors, and timeouts always fall back to the local deterministic classifier.

Complaint content is passed as data to a provider adapter and must be delimited/instruction-isolated by that adapter. Never use provider prose as application state: schema validation is mandatory.
