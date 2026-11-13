# Sprint 13 — Windows, Docker, WSL execution

- **Goal:** Select among Windows, Docker, and WSL2 execution by task requirements and policy.
- **Dependencies:** Sprint 02, Sprint 07.
- **Work:** Capability discovery; environment selection; bounded process/container invocation; explicit optional integration setup.
- **Files:** Execution providers, Doctor checks, tests/docs.
- **Tests:** Missing Docker/WSL; isolation/mount scopes; timeout/cancel; policy choice; no automatic system installation.
- **Acceptance:** Windows baseline works without Docker/WSL; optional environments fail clearly and securely.
- **Rollback:** Disable affected provider and return eligible tasks to pending.
