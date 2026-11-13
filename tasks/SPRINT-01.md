# Sprint 01 — Desktop, backend, SQLite, Doctor

- **Goal:** Create the first runnable Tauri/React desktop and FastAPI sidecar with versioned SQLite/WAL setup and System Doctor.
- **Dependencies:** Sprint 00.
- **Work:** Pin toolchains and dependencies; define health/diagnostics API, local auth bootstrap, migration runner, and a minimal desktop shell.
- **Files:** `apps/desktop/**`, `apps/backend/**`, lockfiles, packaging config, Sprint 01 docs.
- **Tests:** Migration from empty and prior schema; WAL mode; API health/auth; Doctor reports missing tools without mutation; desktop/backend startup and shutdown.
- **Acceptance:** Local app starts per-user, API is loopback-only and authenticated, migrations are repeatable, Doctor reports observed state.
- **Rollback:** Stop app processes; restore prior DB from app-managed backup; revert code while preserving user data.
