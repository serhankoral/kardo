CREATE TABLE memory_items (
    memory_id TEXT PRIMARY KEY NOT NULL,
    scope_type TEXT NOT NULL CHECK (scope_type IN ('global', 'project', 'agent', 'preferences')),
    scope_id TEXT NOT NULL,
    content TEXT NOT NULL,
    provenance TEXT NOT NULL,
    consented_at INTEGER NOT NULL,
    created_at INTEGER NOT NULL
);

CREATE INDEX memory_scope_idx ON memory_items(scope_type, scope_id, created_at DESC);
