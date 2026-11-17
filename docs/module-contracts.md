# Module contracts

| Module | Owns | Must not own |
|---|---|---|
| Desktop | User interaction, task views, approvals, setup flow, fixed backend lifecycle | Persisted credentials, arbitrary shell execution, orchestration policy |
| Backend API | Authenticated local API, validation, application services | Public network listening |
| Task engine | Lifecycle, dependencies, deduplication, recovery, event log | Model execution internals |
| Authorization | Scope checks, approval state, audit records | LLM-based permission decisions |
| Codex adapter | app-server protocol, threads, turns, events, cancellation, approvals | Replacement agent loop or TUI scraping |
| Router/budget | Select verified provider/profile, estimate vs actual usage | Claiming estimates are measured usage |
| AI Prompt Orchestrator (Sprint 16B, acceptance open) | Coordinate Planner/Consultant, memory context, prompt preparation, app-server submission, result classification, bounded retries and run/usage history | Execute tools directly, bypass authorization, invent success, silently reroute, or own provider credentials |
| Memory | Layered, bounded retrieval and provenance | Loading all memory into every turn |
| Connectors | Health and lifecycle for optional services | Global config edits or secret logging |
| Installer | Per-user files, pinned dependencies, two future entrypoints over one signed payload, rollback | Divergent application payloads, policy changes, elevation, removing user data by default |
| Maintenance & Update Manager (proposed) | Signed update metadata, compatibility checks, per-user staging, version activation, backup/migration coordination, rollback and history | Security-policy changes, global runtime/config updates, unsigned execution, user-data deletion |

Contracts are preliminary until their owning sprint is implemented and tested. Changes affecting persistence or protocol boundaries require an ADR.

The desktop's Rust supervisor may hold a per-run backend bearer token in memory and pass it only to the fixed backend process. The token must not enter the webview, logs, persistent configuration, or user-global Codex settings.

The Sprint 03 task API persists project-scoped requests, lifecycle state, dependency edges, ordered audit events, and subtasks. Idempotency keys are unique per resource. Claiming a queued task requires a Sprint 02 single-use approval bound to the request digest, and a bounded lease prevents concurrent claims. Expired claims recover to `interrupted`; resume returns eligible tasks to `queued`. The backend API does not execute arbitrary commands or expose a task-run endpoint.

The Sprint 04 Codex adapter communicates only through the pinned app-server JSON-RPC stdio protocol. It starts under an app-owned `CODEX_HOME`, rejects version/home mismatches, requires a valid task lease for thread/turn operations, persists redacted events, and never parses TUI output. App-server approval requests are rejected until an explicit user-facing approval handler is connected. A live authenticated model turn has not yet been verified.

Sprint 05 OmniRoute health and catalog access is loopback-only. The desktop uses Tauri commands to proxy authenticated backend requests; credential values never cross into WebView responses. The backend stores the user-supplied inference key in current-user DPAPI storage. Sprint 16B adds an explicit Consultant-only completion route that resolves the discovered `kardo-consultant` profile and keeps provider-reported telemetry separate from estimates; it does not replace the Codex App Server Executor. Fixture tests pass, but live inference and usage reconciliation remain unverified. Provider mutation and external-service lifecycle management remain out of scope.

The Maintenance & Update Manager contract is proposed in ADR-0002 and is assigned to Sprint 19; it does not change the scope or dependency order of Sprints 00-18.

The AI Prompt Orchestrator contract is proposed in ADR-0005 and `docs/ai-prompt-orchestrator.md`; its integration work is assigned to proposed Sprint 16B. It composes existing modules and does not replace the app-server engine or the central authorization layer.

ADR-0004 and Sprint 20 propose an NSIS executable and signed PowerShell entrypoint that share the same release payload and maintenance/update transaction; neither method is implemented yet.


The Sprint 06 token-accounting service owns SQLite budgets, atomic reservations, usage provenance/events, and duplicate-context fingerprints. It accepts only scoped identifiers and nonnegative integer counts; it stores no prompt/context text, credentials, or inferred price. Callers reserve before provider execution, then record reported or estimated usage. A reported value may reconcile an estimate for the same operation; reported usage is never relabeled as an estimate or silently discarded on overrun.


The orchestration service owns the planning/run state and strict, inert planner-output schema. It checks task and plan dependency graphs and records plan lifecycle events. Model output can propose only bounded descriptive steps; it cannot supply permissions, capabilities, tools, commands, or paths. A user-issued one-time approval is bound to the plan digest. This approval does not satisfy the independent task execution approval or create a TaskService lease.

Sprint 08 adds persisted Codex turn roles. Executor turns use a workspace-only write sandbox with network disabled; consultant and planner turns use a read-only, network-disabled sandbox and strict structured output schemas. All turns use App Server `on-request` approval. The adapter accepts only `item/commandExecution/requestApproval` when the task has an active one-use EXECUTE lease, the request matches the current Executor thread and turn, and its cwd resolves inside the approved workspace. It never applies an exec-policy amendment or session-wide acceptance; unsupported or out-of-scope requests are denied. Command text is not persisted. Fixture tests cover in-scope accept and out-of-scope denial. Live GUI execution is still subject to runtime verification.

Sprint 09's local model route is a separate explicit Ollama adapter over loopback `/api/version`, `/api/tags`, and `/api/generate`. It discovers installed model names and Qwen families, verifies a requested model is installed, bounds prompts and generated output, disables streaming, and reports unavailable/timeouts without routing elsewhere. The desktop status check is read-only; local generation occurs only after the user presses Run locally. The live local Qwen check ran once; cloud inference was not involved.

Sprint 10 MemoryService stores consented, secret-redacted records in SQLite scopes and returns bounded, provenance-bearing local search results. Mem0 is a separate optional remote search adapter: credentials use current-user DPAPI, scope identifiers are hashed, and each remote query requires explicit consent. Obsidian export writes a new Markdown note only after explicit user action and never overwrites existing files. Retrieval is not automatically injected into Codex turns yet.

Sprint 11 ExperienceService stores project-scoped evidence records. Cross-project sharing is limited to successful test-backed records promoted across two or more projects; standard promotion requires explicit user approval. Failures, stale records, and contradictions remain visible in their owning project. Shared retrieval is opt-in and success-only.

Sprint 12 MemoryMaintenanceService owns dry-run reports and the persisted daily/weekly/monthly due schedule. It never deletes or rewrites source memory. Archive approval creates a preserved snapshot copy and leaves source records intact. Interrupted/failed reports remain auditable and retryable.

Sprint 13 ExecutionProviderSelector discovers Windows/Docker/WSL capabilities and selects a provider under explicit task isolation policy. DockerExecutionRunner performs bounded invocations only with a single-use approval scoped to canonical workspace, pinned image, timeout, and exact argv; it enforces no-pull, network-disabled, read-only root, workspace-only writable mount, resource limits, per-run cidfile cleanup, cancellation/timeout, and bounded output capture. WSL is not treated as a container isolation boundary. Capability checks never install or start optional software. The desktop approval flow remains fail-closed and does not expose container execution yet.

Sprint 15 GeminiNotebookConnector is optional and uses Google's official desktop OAuth with PKCE and the read-only notebook scope. It stores the OAuth client ID in the existing app_settings table and refresh token in current-user DPAPI storage. Listing notebooks is explicit, bounded, and read-only; there are no source/notebook mutation endpoints. The callback is loopback/state constrained and API access remains authenticated. Core Kardo behavior does not require Google configuration; live OAuth/API behavior is not tested without the user's Cloud client and consent.
