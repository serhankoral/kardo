# Sprint 03 — Task management

- **Status:** COMPLETED (2026-11-16)

- **Goal:** Persist the task lifecycle, dependencies, events, deduplication, and recovery.
- **Dependencies:** Sprint 01, Sprint 02.
- **Work:** SQLite task/event/subtask schema and migrations; idempotency; transitions; resume/recovery APIs.
- **Files:** Backend task domain, migrations, tests, module contracts.
- **Tests:** Valid/invalid transitions; duplicate submissions; dependency ordering; interrupted task recovery; transactional event writes.
- **Acceptance:** All requested states are represented; task data and events survive restart; a task cannot execute twice concurrently.
- **Rollback:** Restore a database backup and previous schema-compatible app; never drop user tables automatically.

## Completion evidence

- Migration `0004_tasks.sql` adds persistent tasks, ordered events, dependency edges, subtasks, idempotency constraints, versions, and expiring execution leases.
- Task states: `queued`, `running`, `paused`, `blocked`, `needs_approval`, `interrupted`, `completed`, `failed`, and `cancelled`.
- Authenticated API supports task creation/list/detail, resume, cancel, and subtask creation. Task execution is not exposed over HTTP; the internal claim operation requires a scoped Sprint 02 EXECUTE approval tied to the immutable request digest.
- Task creation and state transitions append events in the same SQLite transaction. Backend startup marks expired leases interrupted; users can resume eligible tasks. Dependency checks prevent claiming until prerequisites complete.
- `apps/backend/.venv/Scripts/python.exe -m unittest discover -s tests -v`: **22 passed**, 0 failed, 0 skipped (2026-11-16).
- Tests cover idempotency, conflicting key reuse, persistence across service reconstruction, dependency ordering, events and rollback, subtasks, lease expiry/recovery, resume, terminal states, API auth, and concurrent single-winner task claims.

## Scope boundary

Task records, API, state management, and the execution claim/lease foundation are complete. Codex turn execution, streamed event ingestion, and cooperative cancellation require Sprint 04 and are not claimed here.
