CREATE TABLE orchestration_runs_v13 (
    task_id TEXT PRIMARY KEY NOT NULL REFERENCES tasks(task_id),
    state TEXT NOT NULL CHECK (state IN (
        'planning', 'awaiting_approval', 'ready', 'running',
        'completed', 'failed', 'blocked', 'cancelled'
    )),
    planner_role TEXT NOT NULL CHECK (planner_role = 'planner'),
    plan_id TEXT,
    reason_code TEXT,
    lease_digest TEXT,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
);

INSERT INTO orchestration_runs_v13 (
    task_id, state, planner_role, plan_id, reason_code, lease_digest, created_at, updated_at
)
SELECT task_id, state, planner_role, plan_id, reason_code, lease_digest, created_at, updated_at
FROM orchestration_runs;

DROP TABLE orchestration_runs;
ALTER TABLE orchestration_runs_v13 RENAME TO orchestration_runs;
