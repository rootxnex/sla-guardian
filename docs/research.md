# AI/NLP MVP notes

## Documentation policy

Every commit affecting the AI/NLP module must update this document (or the relevant AI module documentation) with:

- the feature or behavior changed;
- affected public contracts or configuration;
- tests run and their command; and
- any backend or decision-engine integration impact.

### Change log

#### AI/NLP MVP foundation

- Added validated, structured complaint-analysis schemas and configurable categories, departments, and thresholds.
- Added deterministic classification and routing, provider validation with safe fallback, local duplicate detection, and possible-incident clustering.
- Added a backend integration contract in `ai/README.md`, fixture data, and Node built-in test coverage.
- Verified with `node --test ai/tests/*.test.js` (11 passing tests).
- Integration impact: the backend can call `createAIService().analyzeComplaint(complaint, existingComplaints)`; returned signals remain advisory and do not implement priority, SLA, or escalation decisions.

The MVP deliberately uses deterministic category keyword rules and a local concept-vector similarity fallback. This keeps the service operational without credentials or network access, and makes routing and duplicate suggestions explainable. The local vectors are a conservative hackathon baseline, not measured semantic-retrieval performance.

An optional provider adapter is isolated behind `ComplaintClassifier`; it must return only schema-valid JSON and is never trusted directly. The backend should treat confidence, duplicate candidates, and possible incidents as advisory signals. Department routing is deterministic from the validated category. Priority, SLA, and escalation decisions remain outside this module.



