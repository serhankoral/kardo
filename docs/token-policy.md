# Token and routing policy

Route in this order: deterministic rules; local Qwen for supported lightweight classification when available; then task/profile-specific verified provider options. Use Codex app-server profiles for task execution and allow the Consultant's advisory calls to use a configured supported OpenAI API or another existing provider when privacy settings and budget permit. The verified Luna medium/high/max labels remain policy targets, not hard-coded model IDs. Installed metadata and provider health determine available choices, and provider fallback must be visible and policy-approved.

Track budgets per task, agent, and provider. Distinguish provider-reported usage from estimates. Enforce context and output budgets, detect repeated content, and retrieve only bounded relevant memory. Do not issue a model call merely to choose a model when deterministic rules suffice. The initial Token Optimizer profile is `balanced`; installation remains optional, isolated, version-pinned, and subject to provenance, license, hash, hook-compatibility, and dry-run checks.

The proposed AI Prompt Orchestrator (ADR-0005 / Sprint 16B) must use this policy for both Planner and Consultant calls. Choose from verified available capabilities, user privacy settings, and an explicit task/agent budget; preserve provider model catalogs and do not hard-code unverified model IDs or prices. Deduplicate by normalized task/input/context identity and avoid repeating an unchanged prompt unless the user requests it or new evidence changes the task. Record provider-reported token usage and price-schedule version separately from estimates; unknown pricing remains unknown rather than being presented as actual cost. Every retry or review round consumes the same task-level budget and is bounded by a configured iteration cap.

OmniRoute profiles are local routing policy labels, not model IDs. Route only to IDs and capabilities in the current authenticated catalog, and only to reasoning effort values explicitly advertised by the selected model. Do not infer support from a catalog filter request. The loopback adapter supports health/catalog requests and an explicitly selected Consultant completion; no automatic fallback is allowed. A live provider route requires a user-configured credential and an explicit budget policy. Until a live response proves the telemetry, provider usage/cost stays UNKNOWN; estimates remain separately identified.


## Implemented accounting contract (Sprint 06)

- Set independent input, output, or total-token limits for task, agent, and discovered model IDs. A request must reserve capacity before execution; reservations count toward the limit atomically, including competing concurrent requests.
- Record usage as `reported` or `estimated`. These totals remain separate. A provider report may replace an estimate for the same operation; a second final report is rejected. Measured usage that exceeds a budget is retained and emits a `budget_overrun` event rather than being hidden.
- Record budget updates, reservations, denials, cancellation, usage completion, estimate reconciliation, and overruns without storing prompts or credentials. Provider-reported charges and source-backed tariff estimates are separate; unknown pricing remains unknown.
- Duplicate context detection persists only a SHA-256 fingerprint and occurrence counters. Prompt/context text is normalized in memory and never stored by this subsystem.
- Model profile selection remains deterministic from the authenticated catalog. It does not issue a classifier or provider request.
- Optional Token Optimizer compatibility was not tested or installed.

## Versioned tariff estimates (2026-11-17)

- The backend estimates standard-tier, short-context OpenAI text-token charges for exact GPT-6 model IDs and complete input/output counts. Per user direction, other identified models receive a comparison-only estimate at the GPT-6 Luna input/output rates. `cost_usd` remains provider-reported actual cost; `estimated_cost_usd` is separate and includes a basis and schedule version. The Luna benchmark is not the other provider's invoice price.
- Current schedule (USD per 1M input / output tokens): GPT-6 Luna `$0.10 / $0.50`; GPT-6.1 Terra `$1 / $5`; GPT-6.1 Sol `$2 / $10`; GPT-6 Astra `$10 / $50`.
- Estimates do not account for cached input, cache writes, tools, regional uplift, Fast/Batch/Flex processing, or long context (>272,000 input tokens). These cases remain without a schedule estimate until the request-specific pricing metadata is available. A provider-reported charge takes precedence as actual billing evidence and is never overwritten by an estimate.
- Other OmniRoute providers/models use the GPT-6 Luna rates only as a clearly labeled comparison benchmark unless the gateway reports an actual charge. Local Ollama's estimated benchmark is not an API/electricity/hardware cost. Actual provider monetary cost remains UNKNOWN absent provider telemetry.
- Source: [OpenAI API pricing](https://developers.openai.com/api/docs/pricing), standard rates, checked 2026-11-17. Schedule implementation: `openai-standard-2026-11-17-v1`.
