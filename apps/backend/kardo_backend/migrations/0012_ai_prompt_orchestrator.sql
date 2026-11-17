CREATE TEMP TABLE s16b_codex_sessions AS SELECT * FROM codex_sessions;
CREATE TEMP TABLE s16b_codex_turns AS SELECT * FROM codex_turns;
CREATE TEMP TABLE s16b_codex_events AS SELECT * FROM codex_session_events;

DROP TABLE codex_session_events;
DROP TABLE codex_turns;
DROP TABLE codex_sessions;

CREATE TABLE codex_sessions (
    task_id TEXT PRIMARY KEY NOT NULL REFERENCES tasks(task_id),
    thread_id TEXT UNIQUE NOT NULL,
    workspace TEXT NOT NULL,
    codex_version TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'interrupted', 'completed', 'failed')),
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    role TEXT NOT NULL DEFAULT 'executor'
        CHECK (role IN ('executor', 'consultant', 'planner'))
);

CREATE TABLE codex_turns (
    turn_id TEXT PRIMARY KEY NOT NULL,
    task_id TEXT NOT NULL REFERENCES tasks(task_id),
    status TEXT NOT NULL CHECK (status IN ('running', 'completed', 'failed', 'interrupted')),
    started_at INTEGER NOT NULL,
    finished_at INTEGER,
    error_json TEXT,
    role TEXT NOT NULL DEFAULT 'executor'
        CHECK (role IN ('executor', 'consultant', 'planner'))
);

CREATE INDEX codex_turns_task_idx ON codex_turns (task_id, started_at);

CREATE TABLE codex_session_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL REFERENCES codex_sessions(task_id),
    turn_id TEXT REFERENCES codex_turns(turn_id),
    sequence INTEGER NOT NULL,
    method TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    occurred_at INTEGER NOT NULL,
    UNIQUE (task_id, sequence)
);

INSERT INTO codex_sessions SELECT * FROM s16b_codex_sessions;
INSERT INTO codex_turns SELECT * FROM s16b_codex_turns;
INSERT INTO codex_session_events SELECT * FROM s16b_codex_events;

CREATE TABLE ai_prompt_runs (
    run_id TEXT PRIMARY KEY NOT NULL,
    task_id TEXT NOT NULL REFERENCES tasks(task_id),
    revision INTEGER NOT NULL CHECK (revision > 0),
    fingerprint TEXT NOT NULL,
    context_provenance_json TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN (
        'prepared', 'awaiting_approval', 'executing', 'reviewing',
        'succeeded', 'failed', 'blocked', 'incomplete', 'cancelled'
    )),
    provider_id TEXT,
    model_id TEXT,
    outcome_json TEXT,
    input_tokens INTEGER,
    output_tokens INTEGER,
    usage_provenance TEXT CHECK (usage_provenance IS NULL OR usage_provenance IN ('reported', 'estimated')),
    price_schedule_version TEXT,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    UNIQUE (task_id, fingerprint),
    UNIQUE (task_id, revision)
);

CREATE INDEX ai_prompt_runs_task_idx ON ai_prompt_runs(task_id, revision DESC);

CREATE TABLE ai_prompt_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES ai_prompt_runs(run_id),
    event_type TEXT NOT NULL CHECK (event_type IN (
        'prompt_prepared', 'duplicate_suppressed', 'approval_required',
        'provider_selected', 'turn_started', 'turn_completed', 'run_assessed'
    )),
    details_json TEXT NOT NULL,
    occurred_at INTEGER NOT NULL
);

CREATE INDEX ai_prompt_events_run_idx ON ai_prompt_events(run_id, event_id);

CREATE TEMP TABLE s16b_token_usage_events AS SELECT * FROM token_usage_events;
DROP TABLE token_usage_events;
CREATE TABLE token_usage_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    operation_id TEXT NOT NULL,
    event_type TEXT NOT NULL CHECK (event_type IN (
        'reserved', 'budget_denied', 'reservation_cancelled',
        'usage_recorded', 'usage_recorded_unreserved', 'estimate_replaced', 'estimate_updated',
        'budget_overrun', 'budget_updated', 'budget_removed'
    )),
    details_json TEXT NOT NULL,
    occurred_at INTEGER NOT NULL
);
INSERT INTO token_usage_events SELECT * FROM s16b_token_usage_events;
CREATE INDEX token_usage_events_operation_idx ON token_usage_events(operation_id, event_id);
