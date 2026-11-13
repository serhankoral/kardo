# Sprint 14 — Desktop management interface

- **Goal:** Deliver responsive, accessible views for tasks, agents, memory, providers, tokens, approvals, environments, logs, and settings.
- **Dependencies:** Sprint 01 and relevant owning sprints 03–13.
- **Work:** Dashboard, navigation, bilingual English/Turkish copy, loading/empty/error states.
- **Files:** `apps/desktop/**`, localization resources, UI tests/docs.
- **Tests:** Navigation; API error states; approval interaction; keyboard/accessibility; locale switching; restart state.
- **Acceptance:** All operational state comes from backend contracts; destructive actions are explicit and scoped.
- **Rollback:** Restore prior frontend bundle; backend data/API remain compatible.
