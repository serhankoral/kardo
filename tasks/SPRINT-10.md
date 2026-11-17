# Sprint 10 — Mem0 and Obsidian

- **Status:** COMPLETED (2026-11-16; Mem0 live connection NOT TESTED)
- **Goal:** Add four scoped memory layers using SQLite, optional Mem0 retrieval, and user-selected Obsidian vault.
- **Dependencies:** Sprint 03, Sprint 04, Sprint 07.
- **Work:** Provenance, adaptive bounded retrieval, vault validation, memory consent/settings, connector health.
- **Files:** Memory modules, schema, connectors, tests, `docs/memory-design.md`.
- **Tests:** Layer scoping; minimal/complex retrieval; Mem0 unavailable; Markdown round-trip; vault path validation; no automatic existing-vault edits.
- **Validation:** Full backend suite 67 passed, 0 failed; `npm run build` PASS; `cargo check --locked` PASS. Memory tests cover scope isolation, simple/complex limits, relevance/provenance, consent and secret redaction, Markdown round-trip, vault path checks, explicit non-overwriting export, optional Mem0 unavailable, remote-query consent, stable hashed scope IDs, and bounded remote results. Mem0 HTTP behavior is fixture-tested; no live API key/connection was available. No existing user vault was selected or modified.
- **Acceptance:** PASS for local memory and explicit optional connector contracts. Basic memory remains SQLite-only without Mem0. Remote search sends only the query and hashed scope ID after per-query consent. Obsidian export only creates a new KARDO Markdown note after an explicit action and refuses overwrite.
- **Limitations:** Live Mem0 API and real user Obsidian vault were not tested. Memory retrieval is exposed through a scoped API/UI, but automatic injection into Codex task prompts is deferred to the prompt orchestration sprint.
- **Rollback:** Disable connectors and preserve SQLite/Markdown memory; do not delete vault content.
