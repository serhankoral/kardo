# Sprint 03 — Task management

- **Goal:** Persist the task lifecycle, dependencies, events, deduplication, and recovery.
- **Dependencies:** Sprint 01, Sprint 02.
- **Work:** SQLite task/event/subtask schema and migrations; idempotency; transitions; resume/recovery APIs.
- **Files:** Backend task domain, migrations, tests, module contracts.
- **Tests:** Valid/invalid transitions; duplicate submissions; dependency ordering; interrupted task recovery; transactional event writes.
- **Acceptance:** All requested states are represented; task data and events survive restart; a task cannot execute twice concurrently.
- **Rollback:** Restore a database backup and previous schema-compatible app; never drop user tables automatically.
