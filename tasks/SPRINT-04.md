# Sprint 04 — Codex adapter and sessions

- **Goal:** Integrate Codex 0.167.2 app-server protocol for threads, turns, events, cancellation, approvals, errors, and resume.
- **Dependencies:** Sprint 02, Sprint 03.
- **Work:** Verify protocol/version/capabilities; isolated CODEX_HOME; adapter and session mapping; streamed event persistence.
- **Files:** Backend Codex adapter, protocol fixtures, session schema/migrations, setup docs.
- **Tests:** Protocol handshake; thread/turn event fixtures; cancel; resume; approval; disconnect/restart; unsupported version handling.
- **Acceptance:** Supported app-server integration is evidenced; no TUI parsing or duplicate agent loop; user-global config untouched.
- **Rollback:** Disable Codex execution and preserve task/session records for later migration.
