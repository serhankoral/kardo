# Memory design

Four logical layers are planned: global memory, project memory, agent memory, and user preferences. SQLite owns task/event/experience records and metadata. Obsidian stores user-readable Markdown when the user selects a vault. Mem0 is an optional semantic retrieval connector and must not become a hard dependency for basic task operation.

Retrieval is adaptive: simple tasks receive minimal context; complex tasks may retrieve relevant, provenance-bearing records from scoped layers. Every injected memory item is bounded and traceable. Maintenance may identify duplicates, corruption, conflicts, and stale entries, but permanent deletion or architectural memory changes require user approval.

Shared experience confidence levels: unverified, observed, tested, successful across multiple projects, and standard. Failures are retained with provenance and must not be presented as successful guidance.
