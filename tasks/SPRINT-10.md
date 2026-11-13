# Sprint 10 — Mem0 and Obsidian

- **Goal:** Add four scoped memory layers using SQLite, optional Mem0 retrieval, and user-selected Obsidian vault.
- **Dependencies:** Sprint 03, Sprint 04, Sprint 07.
- **Work:** Provenance, adaptive bounded retrieval, vault validation, memory consent/settings, connector health.
- **Files:** Memory modules, schema, connectors, tests, `docs/memory-design.md`.
- **Tests:** Layer scoping; minimal/complex retrieval; Mem0 unavailable; Markdown round-trip; vault path validation; no automatic existing-vault edits.
- **Acceptance:** Basic tasks work without Mem0; retrieved memory is relevant, bounded, and traceable.
- **Rollback:** Disable connectors and preserve SQLite/Markdown memory; do not delete vault content.
