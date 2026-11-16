# Memory design

Four logical layers are planned: global memory, project memory, agent memory, and user preferences. SQLite owns task/event/experience records and metadata. Obsidian stores user-readable Markdown when the user selects a vault. Mem0 is an optional semantic retrieval connector and must not become a hard dependency for basic task operation.

Retrieval is adaptive: simple tasks receive minimal context; complex tasks may retrieve relevant, provenance-bearing records from scoped layers. Every injected memory item is bounded and traceable. Maintenance may identify duplicates, corruption, conflicts, and stale entries, but permanent deletion or architectural memory changes require user approval.

The proposed AI Prompt Orchestrator is a consumer of this retrieval contract, not a new memory store. It requests only task-relevant records from permitted scopes and carries source/provenance references into the prepared prompt and run record. Mem0 remains optional; the user-selected Obsidian vault is not edited automatically. Remote Consultant calls must honor provider/privacy consent before any retrieved user content is sent.

Shared experience confidence levels: unverified, observed, tested, successful across multiple projects, and standard. Failures are retained with provenance and must not be presented as successful guidance.
