# Module contracts

| Module | Owns | Must not own |
|---|---|---|
| Desktop | User interaction, task views, approvals, setup flow, fixed backend lifecycle | Persisted credentials, arbitrary shell execution, orchestration policy |
| Backend API | Authenticated local API, validation, application services | Public network listening |
| Task engine | Lifecycle, dependencies, deduplication, recovery, event log | Model execution internals |
| Authorization | Scope checks, approval state, audit records | LLM-based permission decisions |
| Codex adapter | app-server protocol, threads, turns, events, cancellation, approvals | Replacement agent loop or TUI scraping |
| Router/budget | Select verified provider/profile, estimate vs actual usage | Claiming estimates are measured usage |
| AI Prompt Orchestrator (proposed) | Coordinate Planner/Consultant, memory context, prompt preparation, app-server submission, result classification, bounded retries and run/usage history | Execute tools directly, bypass authorization, invent success, silently reroute, or own provider credentials |
| Memory | Layered, bounded retrieval and provenance | Loading all memory into every turn |
| Connectors | Health and lifecycle for optional services | Global config edits or secret logging |
| Installer | Per-user files, pinned dependencies, two future entrypoints over one signed payload, rollback | Divergent application payloads, policy changes, elevation, removing user data by default |
| Maintenance & Update Manager (proposed) | Signed update metadata, compatibility checks, per-user staging, version activation, backup/migration coordination, rollback and history | Security-policy changes, global runtime/config updates, unsigned execution, user-data deletion |

Contracts are preliminary until their owning sprint is implemented and tested. Changes affecting persistence or protocol boundaries require an ADR.

The desktop's Rust supervisor may hold a per-run backend bearer token in memory and pass it only to the fixed backend process. The token must not enter the webview, logs, persistent configuration, or user-global Codex settings.

The Sprint 03 task API persists project-scoped requests, lifecycle state, dependency edges, ordered audit events, and subtasks. Idempotency keys are unique per resource. Claiming a queued task requires a Sprint 02 single-use approval bound to the request digest, and a bounded lease prevents concurrent claims. Expired claims recover to `interrupted`; resume returns eligible tasks to `queued`. The backend API does not execute arbitrary commands or expose a task-run endpoint.

The Sprint 04 Codex adapter communicates only through the pinned app-server JSON-RPC stdio protocol. It starts under an app-owned `CODEX_HOME`, rejects version/home mismatches, requires a valid task lease for thread/turn operations, persists redacted events, and never parses TUI output. App-server approval requests are rejected until an explicit user-facing approval handler is connected. A live authenticated model turn has not yet been verified.

The Maintenance & Update Manager contract is proposed in ADR-0002 and is assigned to Sprint 19; it does not change the scope or dependency order of Sprints 00-18.

The AI Prompt Orchestrator contract is proposed in ADR-0005 and `docs/ai-prompt-orchestrator.md`; its integration work is assigned to proposed Sprint 16B. It composes existing modules and does not replace the app-server engine or the central authorization layer.

ADR-0004 and Sprint 20 propose an NSIS executable and signed PowerShell entrypoint that share the same release payload and maintenance/update transaction; neither method is implemented yet.
