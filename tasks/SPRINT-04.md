# Sprint 04 — Codex adapter and sessions

- **Status:** COMPLETED for protocol/client and session foundations (2026-11-16)

- **Goal:** Integrate Codex 0.167.2 app-server protocol for threads, turns, events, cancellation, approvals, errors, and resume.
- **Dependencies:** Sprint 02, Sprint 03.
- **Work:** Verify protocol/version/capabilities; isolated CODEX_HOME; adapter and session mapping; streamed event persistence.
- **Files:** Backend Codex adapter, protocol fixtures, session schema/migrations, setup docs.
- **Tests:** Protocol handshake; thread/turn event fixtures; cancel; resume; approval; disconnect/restart; unsupported version handling.
- **Acceptance:** Supported app-server integration is evidenced; no TUI parsing or duplicate agent loop; user-global config untouched.
- **Rollback:** Disable Codex execution and preserve task/session records for later migration.

## Completion evidence

- Added `apps/backend/kardo_backend/codex_adapter.py`, a JSON-RPC stdio client for the pinned Codex app-server. It requires an absolute executable, isolates `CODEX_HOME`, checks the server's reported home and exact version, sends `initialize`/`initialized`, and supports `thread/start`, `thread/resume`, `turn/start`, `turn/interrupt`, event streaming, and disconnect recovery.
- Codex thread/turn/session events persist in migration `0005_codex_sessions.sql`; event payloads are secret-redacted and oversized payloads are stored as digests. Every thread/turn is gated by a live task lease. Server-initiated approval requests fail closed until a user approval UI is connected.
- Installed CLI check: `codex-cli 0.167.2`; `codex.cmd app-server --help` succeeded. With an isolated temporary `CODEX_HOME`, the real binary returned `userAgent=kardo/0.167.2` and successfully created a real `thread/start` thread. No authenticated model turn was started.
- Fixture tests cover turn events, redaction, cancel/interrupt, resume after disconnect, approval request rejection, unsupported version, lease gating, and persistence.
- `apps/backend/.venv/Scripts/python.exe -m unittest discover -s tests -v`: **25 passed**, 0 failed, 0 skipped (2026-11-16).

## Scope boundary

The app-server protocol and session layer are implemented. Live model output remains **NOT TESTED** because the app-owned isolated CODEX_HOME has no OAuth session and no paid request was initiated. OAuth setup and desktop approval UX remain necessary for the user's end-to-end acceptance; do not claim a successful authenticated Codex turn yet.
