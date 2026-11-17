# Shared experience contract

Sprint 11 stores project-scoped successes and failures with evidence and provenance. The confidence levels are `unverified`, `observed`, `tested`, `successful_across_projects`, and `standard`.

- A record without evidence stays `unverified`.
- An observation with a reference becomes `observed`; test/deployment/user-review evidence becomes `tested`.
- Promotion to `successful_across_projects` requires non-conflicted successful test evidence from at least two distinct projects.
- Promotion to `standard` requires an explicit user approval on the authenticated endpoint.
- Failures are never converted to successes or exposed as shared successes. They remain searchable in their own project.
- A newer record for the same project/topic marks the previous record stale. Opposite outcomes flag all matching topic records as conflicted. Conflicts remain stored and block promotion until explicitly reviewed; the service does not choose a winner.
- Search defaults to the exact project. Shared retrieval is opt-in and returns only verified cross-project successes or standards. Results include outcome, confidence, evidence reference, provenance, stale/conflict flags, and relevance score.

The current retrieval uses deterministic lexical overlap. It does not invoke a model, write memory automatically, or inject records into Codex turns; prompt assembly is a later orchestration integration.
