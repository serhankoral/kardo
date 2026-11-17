# Memory design

Four logical layers are planned: global memory, project memory, agent memory, and user preferences. SQLite owns task/event/experience records and metadata. Obsidian stores user-readable Markdown when the user selects a vault. Mem0 is an optional semantic retrieval connector and must not become a hard dependency for basic task operation.

Retrieval is adaptive: simple tasks receive minimal context; complex tasks may retrieve relevant, provenance-bearing records from scoped layers. Every injected memory item is bounded and traceable. Maintenance may identify duplicates, corruption, conflicts, and stale entries, but permanent deletion or architectural memory changes require user approval.

The proposed AI Prompt Orchestrator is a consumer of this retrieval contract, not a new memory store. It requests only task-relevant records from permitted scopes and carries source/provenance references into the prepared prompt and run record. Mem0 remains optional; the user-selected Obsidian vault is not edited automatically. Remote Consultant calls must honor provider/privacy consent before any retrieved user content is sent.

Shared experience confidence levels: unverified, observed, tested, successful across multiple projects, and standard. Failures are retained with provenance and must not be presented as successful guidance.

## Sprint 10 implementation

SQLite `memory_items` stores four explicit scopes: `global`, `project`, `agent`, and `preferences`. Saving requires a user consent flag; secret-like values are redacted. Search stays local, filters to the exact requested scope plus global defaults and user preferences, ranks lexical matches, and caps both item count and total returned characters (simple: 3 items/1,200 characters; complex: 8 items/6,000 characters). Results include scope, provenance, timestamp and relevance score. Memories are not automatically injected into Codex prompts yet.

Mem0 Platform retrieval is optional and separate from SQLite search. The API key is stored using current-user DPAPI. A remote query requires a per-request consent flag and includes only the search query plus a stable hashed scope identifier; it never uploads SQLite memory contents. Results are capped at 8 items/6,000 characters. Live Mem0 connectivity remains untested until the user configures an API key.

The user can select an existing Obsidian folder and explicitly export a memory as a new note under `KARDO/Memory`. The exporter refuses to overwrite and does not import or modify existing notes. Vault selection and Markdown round-trip tests use temporary directories, not the user's real vault.
