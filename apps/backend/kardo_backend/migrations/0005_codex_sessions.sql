CREATE TABLE codex_sessions (
    task_id TEXT PRIMARY KEY NOT NULL REFERENCES tasks(task_id),
    thread_id TEXT UNIQUE NOT NULL,
    workspace TEXT NOT NULL,
    codex_version TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'interrupted', 'completed', 'failed')),
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
);

CREATE TABLE codex_turns (
    turn_id TEXT PRIMARY KEY NOT NULL,
    task_id TEXT NOT NULL REFERENCES tasks(task_id),
    status TEXT NOT NULL CHECK (status IN ('running', 'completed', 'failed', 'interrupted')),
    started_at INTEGER NOT NULL,
    finished_at INTEGER,
    error_json TEXT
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
