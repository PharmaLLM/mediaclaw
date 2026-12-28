from models.database import database


EDITORIAL_SCHEMA = """
CREATE TABLE editorial_members (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('operator', 'reviewer', 'publisher', 'admin')),
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE editorial_sessions (
    token_hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES editorial_members(id),
    expires_at INTEGER NOT NULL
);
CREATE TABLE editorial_channel (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    name TEXT NOT NULL
);
CREATE TABLE editorial_rule_sets (
    id INTEGER PRIMARY KEY,
    blocked_terms TEXT NOT NULL,
    author_id INTEGER NOT NULL REFERENCES editorial_members(id),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE editorial_items (
    script_id INTEGER PRIMARY KEY REFERENCES content_scripts(id),
    owner_id INTEGER NOT NULL REFERENCES editorial_members(id),
    product TEXT NOT NULL,
    audience TEXT NOT NULL,
    channel TEXT NOT NULL
);
CREATE TABLE editorial_versions (
    id INTEGER PRIMARY KEY,
    script_id INTEGER NOT NULL REFERENCES editorial_items(script_id),
    number INTEGER NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    source_url TEXT NOT NULL DEFAULT '',
    generated_by TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'draft',
    author_id INTEGER NOT NULL REFERENCES editorial_members(id),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (script_id, number)
);
CREATE TABLE editorial_checks (
    version_id INTEGER PRIMARY KEY REFERENCES editorial_versions(id),
    rule_version TEXT NOT NULL,
    result TEXT NOT NULL,
    checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE editorial_reviews (
    version_id INTEGER PRIMARY KEY REFERENCES editorial_versions(id),
    submitted_by INTEGER NOT NULL REFERENCES editorial_members(id),
    submitted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewer_id INTEGER REFERENCES editorial_members(id),
    decided_at TEXT,
    decision TEXT,
    note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE editorial_publications (
    version_id INTEGER PRIMARY KEY REFERENCES editorial_versions(id),
    scheduled_at TEXT NOT NULL,
    scheduled_by INTEGER NOT NULL REFERENCES editorial_members(id),
    status TEXT NOT NULL DEFAULT 'scheduled',
    receipt_url TEXT NOT NULL DEFAULT '',
    published_at TEXT,
    note TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE editorial_tasks (
    id INTEGER PRIMARY KEY,
    script_id INTEGER NOT NULL REFERENCES editorial_items(script_id),
    requested_by INTEGER NOT NULL REFERENCES editorial_members(id),
    base_version_id INTEGER NOT NULL REFERENCES editorial_versions(id),
    result_version_id INTEGER REFERENCES editorial_versions(id),
    status TEXT NOT NULL DEFAULT 'queued',
    attempts INTEGER NOT NULL DEFAULT 0,
    error TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE editorial_audit (
    id INTEGER PRIMARY KEY,
    actor_id INTEGER NOT NULL REFERENCES editorial_members(id),
    action TEXT NOT NULL,
    resource_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

REFERENCE_SCHEMA = """
CREATE TABLE editorial_references (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    scope TEXT NOT NULL,
    effective_on TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    created_by INTEGER NOT NULL REFERENCES editorial_members(id),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

METRICS_SCHEMA = """
CREATE TABLE editorial_metrics (
    version_id INTEGER NOT NULL REFERENCES editorial_publications(version_id),
    report_date TEXT NOT NULL,
    impressions INTEGER NOT NULL,
    clicks INTEGER NOT NULL,
    conversions INTEGER NOT NULL,
    source TEXT NOT NULL,
    recorded_by INTEGER NOT NULL REFERENCES editorial_members(id),
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (version_id, report_date)
);
"""


def migrate_editorial():
    conn = database._get_conn()
    conn.execute("CREATE TABLE IF NOT EXISTS editorial_migrations (version INTEGER PRIMARY KEY)")
    current = conn.execute("SELECT COALESCE(MAX(version), 0) FROM editorial_migrations").fetchone()[0]
    for version, schema in enumerate((EDITORIAL_SCHEMA, REFERENCE_SCHEMA, METRICS_SCHEMA), start=1):
        if version > current:
            try:
                conn.executescript(f"BEGIN;\n{schema}\nINSERT INTO editorial_migrations VALUES ({version});\nCOMMIT;")
            except Exception:
                conn.rollback()
                raise
