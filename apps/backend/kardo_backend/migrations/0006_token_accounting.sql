CREATE TABLE token_budgets (
    scope_type TEXT NOT NULL CHECK (scope_type IN ('task', 'agent', 'model')),
    scope_id TEXT NOT NULL,
    input_limit INTEGER CHECK (input_limit IS NULL OR input_limit >= 0),
    output_limit INTEGER CHECK (output_limit IS NULL OR output_limit >= 0),
    total_limit INTEGER CHECK (total_limit IS NULL OR total_limit >= 0),
    updated_at INTEGER NOT NULL,
    PRIMARY KEY (scope_type, scope_id),
    CHECK (input_limit IS NOT NULL OR output_limit IS NOT NULL OR total_limit IS NOT NULL)
);

CREATE TABLE token_reservations (
    operation_id TEXT PRIMARY KEY NOT NULL,
    task_id TEXT,
    agent_id TEXT,
    model_id TEXT,
    input_tokens INTEGER NOT NULL CHECK (input_tokens >= 0),
    output_tokens INTEGER NOT NULL CHECK (output_tokens >= 0),
    created_at INTEGER NOT NULL
);

CREATE INDEX token_reservations_task_idx ON token_reservations (task_id);
CREATE INDEX token_reservations_agent_idx ON token_reservations (agent_id);
CREATE INDEX token_reservations_model_idx ON token_reservations (model_id);

CREATE TABLE token_usage (
    operation_id TEXT PRIMARY KEY NOT NULL,
    task_id TEXT,
    agent_id TEXT,
    model_id TEXT,
    provider_id TEXT,
    input_tokens INTEGER NOT NULL CHECK (input_tokens >= 0),
    output_tokens INTEGER NOT NULL CHECK (output_tokens >= 0),
    provenance TEXT NOT NULL CHECK (provenance IN ('reported', 'estimated')),
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
);

CREATE INDEX token_usage_task_idx ON token_usage (task_id);
CREATE INDEX token_usage_agent_idx ON token_usage (agent_id);
CREATE INDEX token_usage_model_idx ON token_usage (model_id);

CREATE TABLE token_usage_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    operation_id TEXT NOT NULL,
    event_type TEXT NOT NULL CHECK (event_type IN (
        'reserved', 'budget_denied', 'reservation_cancelled',
        'usage_recorded', 'usage_recorded_unreserved', 'estimate_replaced',
        'budget_overrun', 'budget_updated', 'budget_removed'
    )),
    details_json TEXT NOT NULL,
    occurred_at INTEGER NOT NULL
);

CREATE INDEX token_usage_events_operation_idx ON token_usage_events (operation_id, event_id);

CREATE TABLE context_fingerprints (
    task_id TEXT NOT NULL,
    agent_id TEXT NOT NULL DEFAULT '',
    fingerprint TEXT NOT NULL,
    seen_count INTEGER NOT NULL CHECK (seen_count > 0),
    first_seen INTEGER NOT NULL,
    last_seen INTEGER NOT NULL,
    PRIMARY KEY (task_id, agent_id, fingerprint)
);
