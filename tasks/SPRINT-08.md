# Sprint 08 — Executor and consultant

- **Status:** COMPLETED (2026-11-16; backend policy contract)
- **Goal:** Implement executor and consultant roles as policies over Codex turns.
- **Dependencies:** Sprint 07.
- **Work:** Controlled execution, review requests, structured findings, cancellation and result reporting.
- **Files:** Agent role definitions, orchestration modules, tests/docs.
- **Tests:** `apps/backend/.venv/Scripts/python.exe -m unittest discover -s tests -v` — 52 passed, 0 failed. Role fixture verifies consultant read-only/no-network plus structured output schema; executor workspace-only write/no-network; role persistence on resume; RPC error is surfaced and rejected turn is not persisted; existing interrupt and task-lease checks pass.
- **Acceptance:** PASS for the backend role-policy/session contract. Both roles operate through Codex app-server sessions and require the existing task lease and authorization gate. No alternate provider route or fallback exists.
- **Limitations:** No live model turn was run. The desktop approval UI and user-facing role selector are not connected; app-server approval requests continue to fail closed. The suite emitted one non-fatal socket `ResourceWarning`; process exit code was 0.
- **Rollback:** Disable role routes and preserve their task/event histories.
