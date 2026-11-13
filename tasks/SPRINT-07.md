# Sprint 07 — Orchestrator and planner

- **Goal:** Coordinate tasks, policy checks, role assignment, plans, and dependencies.
- **Dependencies:** Sprint 03, Sprint 04, Sprint 06.
- **Work:** Orchestrator state machine; planner output schema; plan validation and approval gates.
- **Files:** Backend orchestration/planning modules, UI contracts, tests.
- **Tests:** Deterministic rule routing; plan validation; dependency graph; rejected plan; budget/policy enforcement.
- **Acceptance:** Orchestrator remains authoritative; model plans cannot grant permissions or bypass approval.
- **Rollback:** Disable planning and return tasks to queued state without deleting plans/events.
