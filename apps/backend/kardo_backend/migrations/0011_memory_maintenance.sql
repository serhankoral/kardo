CREATE TABLE maintenance_schedules (
    schedule_name TEXT PRIMARY KEY NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
    interval_seconds INTEGER NOT NULL,
    last_run INTEGER,
    next_run INTEGER NOT NULL
);

CREATE TABLE maintenance_reports (
    report_id TEXT PRIMARY KEY NOT NULL,
    schedule_name TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('running', 'completed', 'failed', 'interrupted')),
    summary_json TEXT NOT NULL,
    started_at INTEGER NOT NULL,
    completed_at INTEGER,
    error_code TEXT
);

CREATE TABLE maintenance_archive (
    report_id TEXT NOT NULL REFERENCES maintenance_reports(report_id),
    proposal_id TEXT NOT NULL,
    source_table TEXT NOT NULL CHECK (source_table IN ('memory_items', 'experience_items')),
    source_id TEXT NOT NULL,
    record_json TEXT NOT NULL,
    approval_at INTEGER NOT NULL,
    PRIMARY KEY (report_id, proposal_id)
);

CREATE INDEX maintenance_report_schedule_idx ON maintenance_reports(schedule_name, started_at DESC);
