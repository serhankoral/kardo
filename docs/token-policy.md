# Token and routing policy

Route in this order: deterministic rules; local Qwen for supported lightweight classification when available; verified Codex Luna medium for ordinary work; verified Luna high for complex planning; verified Luna max for critical review. The requested names are policy labels, not hard-coded model IDs. Installed metadata and provider health determine available choices.

Track budgets per task, agent, and provider. Distinguish provider-reported usage from estimates. Enforce context and output budgets, detect repeated content, and retrieve only bounded relevant memory. Do not issue a model call merely to choose a model when deterministic rules suffice. The initial Token Optimizer profile is `balanced`; installation remains optional, isolated, version-pinned, and subject to provenance, license, hash, hook-compatibility, and dry-run checks.
