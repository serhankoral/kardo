# Sprint 06 — Token optimization

- **Goal:** Apply deterministic routing and honest usage/budget accounting.
- **Dependencies:** Sprint 05.
- **Work:** Task/agent/model budgets; context/output controls; duplicate context detection; usage provenance; optional isolated Token Optimizer compatibility check.
- **Files:** Router/budget modules, migrations, tests, token policy docs.
- **Tests:** Budget boundaries; reported versus estimated usage; repeated-content detection; no unnecessary classifier call; profile behavior.
- **Acceptance:** Estimates never appear as actual usage; calls and budget decisions are traceable.
- **Rollback:** Turn off optimization policy and retain raw usage provenance/events.
