CREATE TABLE experience_items (
    experience_id TEXT PRIMARY KEY NOT NULL,
    project_id TEXT NOT NULL,
    topic TEXT NOT NULL,
    summary TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK (outcome IN ('success', 'failure')),
    confidence TEXT NOT NULL CHECK (confidence IN (
        'unverified', 'observed', 'tested', 'successful_across_projects', 'standard'
    )),
    evidence_kind TEXT,
    evidence_ref TEXT,
    provenance TEXT NOT NULL,
    stale INTEGER NOT NULL DEFAULT 0 CHECK (stale IN (0, 1)),
    conflicted INTEGER NOT NULL DEFAULT 0 CHECK (conflicted IN (0, 1)),
    created_at INTEGER NOT NULL
);

CREATE INDEX experience_project_topic_idx ON experience_items(project_id, topic, created_at DESC);
CREATE INDEX experience_topic_confidence_idx ON experience_items(topic, confidence, outcome);
