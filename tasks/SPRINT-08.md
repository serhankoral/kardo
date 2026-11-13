# Sprint 08 — Executor and consultant

- **Goal:** Implement executor and consultant roles as policies over Codex turns.
- **Dependencies:** Sprint 07.
- **Work:** Controlled execution, review requests, structured findings, cancellation and result reporting.
- **Files:** Agent role definitions, orchestration modules, tests/docs.
- **Tests:** Role assignment; scoped execution; consultant read-only behavior; cancel/error propagation; no hidden provider fallback.
- **Acceptance:** Both roles use Codex sessions and central task/authorization control.
- **Rollback:** Disable role routes and preserve their task/event histories.
