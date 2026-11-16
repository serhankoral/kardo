CREATE TABLE security_approvals (
    approval_id TEXT PRIMARY KEY NOT NULL,
    token_digest TEXT UNIQUE NOT NULL,
    capability TEXT NOT NULL CHECK (capability IN ('EXECUTE', 'ADMIN')),
    resource_digest TEXT NOT NULL,
    scope_digest TEXT NOT NULL,
    issued_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    consumed_at INTEGER,
    revoked_at INTEGER,
    CHECK (expires_at > issued_at)
);

CREATE INDEX security_approvals_expiry_idx
    ON security_approvals (expires_at, consumed_at, revoked_at);

CREATE TABLE security_audit_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    occurred_at INTEGER NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('user', 'desktop', 'model', 'backend')),
    event_type TEXT NOT NULL,
    capability TEXT NOT NULL CHECK (capability IN ('READ', 'PROPOSE', 'EXECUTE', 'ADMIN', 'APPROVAL')),
    scope_digest TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK (outcome IN ('ALLOW', 'DENY')),
    reason_code TEXT NOT NULL,
    request_id TEXT NOT NULL
);

CREATE INDEX security_audit_events_time_idx
    ON security_audit_events (occurred_at, event_id);
