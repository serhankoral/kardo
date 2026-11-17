CREATE TABLE orchestration_runs (
    task_id TEXT PRIMARY KEY NOT NULL REFERENCES tasks(task_id),
    state TEXT NOT NULL CHECK (state IN (
        'planning', 'awaiting_approval', 'ready', 'running',
        'completed', 'failed', 'blocked'
    )),
    planner_role TEXT NOT NULL CHECK (planner_role = 'planner'),
    plan_id TEXT,
    reason_code TEXT,
    lease_digest TEXT,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
);

CREATE TABLE plans (
    plan_id TEXT PRIMARY KEY NOT NULL,
    task_id TEXT NOT NULL REFERENCES tasks(task_id),
    digest TEXT NOT NULL,
    plan_json TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('validated', 'approved')),
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    UNIQUE (task_id, digest)
);

CREATE INDEX plans_task_idx ON plans (task_id, created_at, plan_id);

CREATE TABLE orchestration_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL REFERENCES tasks(task_id),
    plan_id TEXT REFERENCES plans(plan_id),
    event_type TEXT NOT NULL CHECK (event_type IN (
        'planning_started', 'planner_output_rejected', 'plan_validated',
        'plan_approved', 'execution_started', 'run_finished'
    )),
    details_json TEXT NOT NULL,
    occurred_at INTEGER NOT NULL
);

CREATE INDEX orchestration_events_task_idx ON orchestration_events (task_id, event_id);
