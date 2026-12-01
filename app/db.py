"""SQLite database schema, connection management, and GxP immutability triggers."""
import sqlite3
from pathlib import Path
from app.config import DEFAULT_DB_PATH

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('ANALYST', 'ENGINEER', 'QA_APPROVER', 'ADMIN')),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS deviations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_number TEXT UNIQUE NOT NULL,
    source_system TEXT NOT NULL,
    instrument_id TEXT,
    batch_lot TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('MINOR', 'MAJOR', 'CRITICAL')),
    status TEXT NOT NULL CHECK (status IN ('OPEN', 'UNDER_INVESTIGATION', 'CAPA_LINKED', 'CLOSED')),
    description TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS capas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_number TEXT UNIQUE NOT NULL,
    deviation_id INTEGER REFERENCES deviations(id),
    title TEXT NOT NULL,
    root_cause TEXT,
    action_plan TEXT,
    owner_username TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN (
        'OPEN', 'INVESTIGATION', 'ACTION_COMPLETE', 'EFFECTIVENESS_VERIFIED', 'CLOSED'
    )),
    effectiveness_notes TEXT,
    created_at TEXT NOT NULL,
    closed_at TEXT
);

CREATE TABLE IF NOT EXISTS electronic_signatures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type TEXT NOT NULL,
    entity_id INTEGER NOT NULL,
    record_version_hash TEXT NOT NULL,
    signer_username TEXT NOT NULL,
    meaning TEXT NOT NULL CHECK (meaning IN ('AUTHOR', 'REVIEWER', 'EXECUTOR', 'QA_APPROVER')),
    signed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp_utc TEXT NOT NULL,
    actor_username TEXT NOT NULL,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id INTEGER NOT NULL,
    field_name TEXT,
    old_value TEXT,
    new_value TEXT,
    reason_for_change TEXT NOT NULL,
    prev_hash TEXT NOT NULL,
    entry_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS idempotency_keys (
    idempotency_key TEXT PRIMARY KEY,
    response_status INTEGER NOT NULL,
    response_body TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dead_letter_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_system TEXT NOT NULL,
    idempotency_key TEXT,
    raw_payload TEXT NOT NULL,
    error_reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'UNRESOLVED' CHECK (status IN ('UNRESOLVED', 'REPROCESSED')),
    created_at TEXT NOT NULL
);

-- Database-level immutability enforcement (21 CFR Part 11 / ALCOA+)
CREATE TRIGGER IF NOT EXISTS trg_audit_log_no_update
BEFORE UPDATE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'GxP immutable table: UPDATE prohibited on audit_log');
END;

CREATE TRIGGER IF NOT EXISTS trg_audit_log_no_delete
BEFORE DELETE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'GxP immutable table: DELETE prohibited on audit_log');
END;

CREATE TRIGGER IF NOT EXISTS trg_esign_no_update
BEFORE UPDATE ON electronic_signatures
BEGIN
    SELECT RAISE(ABORT, 'GxP immutable table: UPDATE prohibited on electronic_signatures');
END;

CREATE TRIGGER IF NOT EXISTS trg_esign_no_delete
BEFORE DELETE ON electronic_signatures
BEGIN
    SELECT RAISE(ABORT, 'GxP immutable table: DELETE prohibited on electronic_signatures');
END;
"""


def get_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with row_factory and foreign keys enabled."""
    path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Path | str | None = None) -> Path:
    """Initialize schema and immutability triggers."""
    path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    with get_connection(path) as conn:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    return path
