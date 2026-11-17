ALTER TABLE codex_sessions
    ADD COLUMN role TEXT NOT NULL DEFAULT 'executor'
    CHECK (role IN ('executor', 'consultant'));

ALTER TABLE codex_turns
    ADD COLUMN role TEXT NOT NULL DEFAULT 'executor'
    CHECK (role IN ('executor', 'consultant'));
