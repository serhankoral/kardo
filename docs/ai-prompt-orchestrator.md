# AI Prompt Orchestrator

**Status:** IN_PROGRESS; implementation is assigned to Sprint 16B. Current implementation and evidence are recorded in `tasks/SPRINT-16B-AI-PROMPT-ORCHESTRATOR.md`; unresolved acceptance criteria remain blockers.

## Purpose and boundaries

The AI Prompt Orchestrator turns a user task into a bounded, reviewable workflow: analyze the task, prepare a suitable prompt, route it, submit execution through Codex app-server, and report what succeeded, failed, or remains incomplete.

It composes Kardo's existing Planner (Sprint 07), Consultant and Executor (Sprint 08), Router/budget (Sprints 05–06), Codex adapter (Sprint 04), memory retrieval (Sprint 10), task/authorization services (Sprints 02–03), and desktop views (Sprint 14). By default, Planner, Consultant, and Executor all use the user's active Codex CLI session through Codex app-server. A separate OpenAI API key is not required. The orchestrator is not a replacement agent loop: it does not scrape Codex terminal output, execute tools itself, infer authorization from model output, or replace app-server turns, events, cancellation, or approvals.

## Proposed workflow

```mermaid
flowchart TD
    A[User task] --> B[Task identity and deduplication]
    B --> C[Planner: structured task brief]
    C --> D[Bounded memory retrieval with provenance]
    D --> E[Router and budget: verified provider/model]
    E --> F[Consultant: optional advisory review]
    F --> G[Prompt validation and approval gate]
    G --> H[Codex app-server thread/turn]
    H --> I[Structured event and result assessment]
    I --> J{Complete with evidence?}
    J -->|Yes| K[Report success, failures, and remaining work]
    J -->|No, within limits| C
    J -->|No, limit reached| K
```

1. Create or resume a task record. Derive a stable task identity from normalized user input and relevant scope; detect an identical in-flight or completed request before spending another model call.
2. Reuse the Planner role to produce a validated brief: goal, constraints, acceptance evidence, permitted scope, risk class, and missing inputs. Deterministic routing handles simple requests without an extra classifier call.
3. Retrieve only relevant, bounded, provenance-bearing memory from permitted SQLite layers and, when configured, Mem0 or the user-selected Obsidian vault. If a remote Consultant provider would receive user/project content, apply privacy settings and the required consent before sending it.
4. Select provider and model through the existing Router using this priority and policy:
   - **Default:** the active Codex CLI session through Codex app-server for Planner, Consultant, and Executor roles. Reuse the user's existing supported Codex authentication; do not require a separate OpenAI API key.
   - **Local alternative:** Ollama for roles/tasks whose installed model capabilities meet the requirement and whose use is allowed by the user's provider policy. Ollama does not silently replace Codex Executor tool execution or app-server approvals.
   - **Consultant option:** the user may explicitly choose a configured OmniRoute `kardo-consultant` route for one advisory review. Only discovered models and verified metadata are eligible; the request must satisfy privacy consent and budget policy. Reported provider/model/usage is recorded separately from estimates. This option does not submit the Executor coding turn through OmniRoute.
   - **Explicit API option:** a supported OpenAI API route may be used only after the user explicitly configures it and the task's privacy/provider policy permits sending that content. API entitlement and billing are separate from ChatGPT subscriptions.
   Provider changes follow the user's saved policy or explicit per-run choice. Never silently fall back or cross a local/cloud privacy boundary. If the selected provider is unavailable and no permitted alternative is configured, preserve the task and report it as blocked.
5. Prepare a prompt from the validated brief, allowed context, acceptance checks, and explicit instructions. Validate size and scope before submission. Present approval for critical operations using the existing authorization and Codex approval mechanisms.
6. Submit the execution prompt through the supported Codex app-server protocol and consume its structured events. Preserve thread/session mapping, cancellation, and approval behavior in the existing Codex adapter.
7. Assess results using structured Codex events, tool outcomes, and the brief's acceptance evidence. Report successful work, failed work, and unattempted or unresolved work separately. A natural-language claim alone is not proof of completion.
8. A bounded Planner/Consultant review may prepare one revised prompt when new evidence justifies it. Stop at the configured iteration, time, output, or token limit; cancellation and limit exhaustion produce an incomplete result, not a false success.

## Provider and offline behavior

- Provider/model identifiers and reasoning capabilities come from installed/provider metadata. Preserve the provider's original model catalog; aliases are Kardo policy labels only.
- Codex app-server using the active Codex CLI session is the default and does not require a separate OpenAI API key.
- Ollama remains an optional local route when its discovered capabilities support the role/task. It cannot replace Codex app-server's Executor approvals or tool execution.
- OpenAI API access is optional, Consultant-advisory only by default, and requires explicit user configuration. It is distinct from a ChatGPT subscription. Store its credential in the approved OS credential store and pass it only to the selected adapter.
- OmniRoute may be selected explicitly for Consultant advisory calls through the saved `kardo-consultant` profile. Its live completion and usage metadata must be proven separately; its health/model catalog cannot be treated as inference evidence. It is not the Executor tool runtime.
- When a provider is absent or unavailable, follow the saved provider/privacy policy; request a per-run choice when the policy does not already permit an alternative. Never silently reroute content across privacy boundaries.
- If no eligible provider is available, preserve the task and prepared brief and report a recoverable blocked state. Do not repeatedly probe providers or retry without budget and timeout checks.
- Consultant advice is advisory. Planner plans, Consultant findings, and retrieved memories cannot grant permissions or change authorization decisions.

## Prompt efficiency and accounting

- Avoid a model call when deterministic rules suffice. Cache only safe, versioned reusable prompt fragments; do not reuse stale task-specific conclusions.
- Compute a normalized task/context fingerprint to suppress unchanged duplicate submissions. A changed acceptance target, user instruction, or relevant evidence creates a new revision.
- Enforce task, agent, provider, context, output, elapsed-time, retry, and review-round budgets before each call. Preserve the same task-level limit across provider changes; fallback calls do not reset token or cost budgets.
- Persist run IDs, task revision, role, provider/model, prompt template/version, context provenance IDs, outcome classification, timestamps, provider-reported input/output usage, and applicable price-schedule version.
- Keep estimates distinct from provider-reported usage. Record cost as measured only when usage and a known applicable price are both available; otherwise mark it estimated or unknown.
- Do not persist full raw prompts or completions in logs by default. Store redacted summaries and stable hashes; apply user retention settings to any optional transcript history. Never store credentials, authorization headers, or tokens in run history.

## Security and approval rules

All external calls and Codex turns use argument arrays/structured protocol calls, bounded timeouts, cancellation, redacted errors, and loop limits. Validate the Planner schema and result schema. Apply scope checks before reading files or starting work. Critical changes require the central single-use approval and any Codex app-server tool approval. The model cannot self-approve. A failed provider call must not trigger an unapproved fallback or duplicate task execution.

## Persistence and observability

The task/event store remains the source of truth. Add a versioned migration for orchestration runs, prompt revisions/fingerprints, stage outcomes, usage provenance, and cost records; do not make a provider-specific conversation store authoritative. Each run has explicit states such as queued, analyzing, awaiting approval, executing, reviewing, succeeded, failed, cancelled, blocked, and incomplete. State transitions and retries are idempotent and auditable. Logs contain correlation IDs and redacted diagnostics, never secrets.

## Acceptance evidence for Sprint 16B

Sprint 16B should prove: Planner and Consultant roles are reused; app-server receives prompts over the supported protocol; provider/model selection honors discovered capabilities and budgets; optional API and local/no-API paths are explicit; scoped memory provenance survives prompt preparation; duplicate prompts are suppressed; results distinguish success, failure, and incomplete work; critical operations remain approval-gated; timeouts/cancellation/iteration caps work; token/cost records preserve reported-versus-estimated provenance; and secrets are absent from logs and persistence. Cross-module tests must use fixtures for repeatable provider behavior and a real local app-server capability check when available.

## Verified artifact assertion and process evidence — 2026-11-16

Executor tasks may optionally include an expected workspace-relative file and SHA-256. The backend rejects traversal, symlink, and non-regular-file targets; it records byte count and both hashes. A mismatch or missing asserted output fails the task; without an explicit assertion, semantic correctness remains `UNKNOWN`. Executor outcome evidence also captures Toolhelp process descendants while running and before/after root shutdown, keyed by PID plus creation time. Automated fixture coverage passed; a new authenticated GUI run using the fields is still required before claiming live acceptance.