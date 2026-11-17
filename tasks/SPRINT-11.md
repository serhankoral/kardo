# Sprint 11 — Shared experience

- **Status:** COMPLETED (2026-11-16)
- **Goal:** Record reusable successes and failures with confidence levels and provenance.
- **Dependencies:** Sprint 10.
- **Work:** Experience schema, project boundaries, confidence promotion, retrieval controls.
- **Files:** Experience engine, migrations, tests, docs.
- **Tests:** Confidence progression; cross-project isolation; failure retrieval; provenance and stale/contradictory records.
- **Validation:** Full backend suite 71 passed, 0 failed; `npm run build` PASS; `cargo check --locked` PASS. Tests cover unverified→tested→successful_across_projects→user-approved standard progression, cross-project retrieval gates, failure visibility, provenance, stale updates, contradiction blocking, and authenticated API flow.
- **Acceptance:** PASS. Promotion to cross-project success requires test-backed success from at least two distinct projects. Standard promotion requires an explicit approval flag. Failures remain failures, are not shared, and remain searchable in their originating project. Conflicts are retained and flagged rather than auto-resolved.
- **Rollback:** Disable shared retrieval; preserve records for review.
