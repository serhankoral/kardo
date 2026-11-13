# Module contracts

| Module | Owns | Must not own |
|---|---|---|
| Desktop | User interaction, task views, approvals, setup flow | Secrets, direct shell execution, orchestration policy |
| Backend API | Authenticated local API, validation, application services | Public network listening |
| Task engine | Lifecycle, dependencies, deduplication, recovery, event log | Model execution internals |
| Authorization | Scope checks, approval state, audit records | LLM-based permission decisions |
| Codex adapter | app-server protocol, threads, turns, events, cancellation, approvals | Replacement agent loop or TUI scraping |
| Router/budget | Select verified provider/profile, estimate vs actual usage | Claiming estimates are measured usage |
| Memory | Layered, bounded retrieval and provenance | Loading all memory into every turn |
| Connectors | Health and lifecycle for optional services | Global config edits or secret logging |
| Installer | Per-user files, pinned dependencies, rollback | Removing user data by default |

Contracts are preliminary until their owning sprint is implemented and tested. Changes affecting persistence or protocol boundaries require an ADR.
