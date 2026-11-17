# ADR-0005: AI Prompt Orchestrator composes existing Kardo roles and providers

- **Status:** Accepted; Sprint 16B implementation is in progress and acceptance is open
- **Date:** 2026-11-14
- **Scope:** Sprint 16B prompt analysis, provider routing, Codex submission, result evaluation, memory context, safety, and accounting. This decision does not change Sprint 01.

## Context

Kardo's architecture already assigns task planning and orchestration to Kardo, model execution to the supported Codex app-server, capability-aware provider selection to Router/budget, and bounded memory to the SQLite/Mem0/Obsidian layer. Planner, Consultant, and Executor are planned as role policies in Sprints 07 and 08. The default must use the user's existing Codex CLI authentication session through app-server, without requiring a separate OpenAI API key. Ollama remains an optional local alternative; a supported OpenAI API is opt-in only.

## Decision

Add an AI Prompt Orchestrator that composes the existing Planner, Consultant, and Executor roles with the task store, Router/budget, memory retrieval, authorization service, and Codex app-server adapter. By default, Planner, Consultant, and Executor use the active Codex CLI session through the supported app-server protocol. The Planner makes a structured task brief, the Consultant provides advisory review, and the Executor submits the approved task turn. The Consultant may explicitly use the configured OmniRoute `kardo-consultant` profile; this does not route the Executor coding turn through OmniRoute. Do not require a separate OpenAI API key, create a second executor loop, or parse TUI output.

Ollama is an optional local alternative for roles and tasks its discovered model capabilities support; it does not silently replace Codex app-server execution or tool approvals. The Consultant may use a supported OpenAI API or an explicitly selected OmniRoute route only when the user configures that provider and the active privacy/budget policy allows the request. API access is distinct from ChatGPT subscription access. Provider transitions require an existing user policy or a user choice for that run. If the preferred provider is unavailable and no policy-approved alternative exists, preserve the task and report a blocked state rather than switching silently.

Select provider/model deterministically from verified capability metadata, task class, user choice, privacy class, availability, and budgets. Reuse bounded, provenance-bearing memory only from authorized SQLite/Mem0/selected Obsidian scopes. Keep the authorization layer authoritative: Planner and Consultant outputs cannot grant access or approve actions. Critical operations require user approval and any Codex app-server approval.

Bound prompt size, elapsed time, output, token cost, retries, and review rounds for every provider. Apply one task-level budget across role calls and provider transitions; a fallback does not reset usage limits. Deduplicate unchanged task/context revisions before issuing model calls. Persist run state, outcomes, provider/model, prompt/context fingerprints, actual-versus-estimated usage, and applicable price schedule without logging API keys, tokens, or raw prompts by default. The evaluator must separate successful work, failed work, and work not attempted or unresolved, and require evidence for completion.

## Consequences

- Sprints 04–10 and 14 provide the owning foundations; proposed Sprint 16B integrates them after Sprint 16 cross-module validation and before release work.
- Existing sprint scopes remain unchanged. Sprint 16B contains the new cross-module implementation and its acceptance suite.
- The new run-history records require a versioned migration and retention/redaction rules.
- The active Codex CLI session is the default authentication path; no separate OpenAI API key is required for Planner, Consultant, or Executor use through Codex app-server.
- OpenAI API access requires explicit user configuration, a separately held credential, and any applicable API entitlement. No API key, billing, or provider account is assumed or enabled by this decision.
- OmniRoute Consultant completion requires the user's saved gateway credential, a discovered `kardo-consultant` model profile, and explicit per-review provider selection. It records actual gateway telemetry separately from estimates. Live inference and usage reconciliation remain unverified.
- Ollama may provide a local alternative only for verified capabilities. It does not acquire Codex's execution or approval authority.
- If a provider cannot report actual token usage or applicable price is unknown, Kardo must label usage/cost as estimated or unknown.

## Alternatives considered

- **Replace Codex app-server with a Kardo-owned agent loop:** Rejected; this duplicates execution, approval, session, and tool behavior and conflicts with ADR-0001.
- **Use ChatGPT browser/UI automation:** Rejected; use supported provider APIs or configured local/Codex routes only.
- **Require a separate OpenAI API key for all roles:** Rejected; use the active Codex CLI session by default and keep Ollama available as a local alternative.
- **Enable OpenAI API automatically when available:** Rejected; remote provider use requires explicit user configuration and must follow privacy policy.
- **Silently fall back to any available provider:** Rejected because it can violate user privacy, cost, or local-only requirements.
- **Store complete prompts and outputs in logs:** Rejected because it increases exposure of workspace and personal data; use redacted summaries and identifiers by default.

## Planned implementation order

1. Complete foundations in Sprints 04–10: Codex protocol, provider catalog/routing, budgets, task/planner/consultant roles, and memory provenance.
2. Complete Sprint 14 interfaces and Sprint 16 cross-module/security validation.
3. Implement the integration workflow, persistence migration, approvals, deduplication, bounded retries, provider choices, and accounting in Sprint 16B.
4. Validate the orchestrator on an authorized build/test environment and include its evidence in pre-release validation before Sprints 17–18. Keep Sprint 20 package parity and Smart App Control tests separate.
