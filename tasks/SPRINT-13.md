# Sprint 13 — Windows, Docker, WSL execution

- **Status:** COMPLETED (2026-11-16).
- **Goal:** Select among Windows, Docker, and WSL2 execution by task requirements and policy.
- **Dependencies:** Sprint 02, Sprint 07.
- **Work:** Capability discovery; environment selection; bounded process/container invocation; explicit optional integration setup.
- **Files:** Execution providers, Doctor checks, tests/docs.
- **Tests:** Missing Docker/WSL; isolation/mount scopes; timeout/cancel; policy choice; no automatic system installation.
- **Validation:** Focused execution tests 7 passed; backend full suite 85 passed, 0 failed. A real approval-bound invocation using the locally available pinned `mcr.microsoft.com/playwright:v1.55.0-noble` image printed `KARDO_S13_CONTAINER_OK` and exited 0. A separate 2-second timeout stopped a deliberately long-running container; the host's running-container ID set was unchanged before and after. Unit tests verify exact one-use approval, cancellation, per-run CID targeting, bounded output, pinned image, no-pull, isolation, and failure without authorization. No image was pulled or software installed.
- **Acceptance:** PASS. Capability discovery/policy selection, bounded container invocation, timeout and cancel handling, and process/container isolation are validated. Initial live invocation failed with Docker exit 125 because `--mount` incorrectly contained `,rw`; the mount syntax was corrected and the real invocation then passed. Initial test-harness assertions also failed and were corrected; final focused and full suites pass.
- **Limitations:** No WSL user distribution exists (only `docker-desktop` is installed), so WSL workload execution remains unavailable and explicit WSL selection fails closed. The desktop has no user approval grant UI; the execution runner is a backend primitive and UI execution remains unavailable/fail-closed. No automatic fallback occurs for an explicitly requested unavailable provider.
- **Rollback:** Disable affected provider and return eligible tasks to pending.
