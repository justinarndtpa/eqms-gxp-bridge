"""21 CFR Part 11 / ALCOA+ immutable SHA-256 hash-chained audit trail."""
import hashlib
import sqlite3
from datetime import datetime, timezone


def utc_now_iso() -> str:
    """Return ISO-8601 UTC timestamp with second precision."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def compute_entry_hash(
    *,
    timestamp_utc: str,
    actor_username: str,
    action: str,
    entity_type: str,
    entity_id: int,
    field_name: str | None,
    old_value: str | None,
    new_value: str | None,
    reason_for_change: str,
    prev_hash: str,
) -> str:
    """Compute canonical SHA-256 hash linking this audit record to prev_hash."""
    canonical = "|".join([
        timestamp_utc,
        actor_username,
        action,
        entity_type,
        str(entity_id),
        field_name or "",
        old_value or "",
        new_value or "",
        reason_for_change,
        prev_hash,
    ])
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def log_audit_event(
    conn: sqlite3.Connection,
    *,
    actor_username: str,
    action: str,
    entity_type: str,
    entity_id: int,
    reason_for_change: str,
    field_name: str | None = None,
    old_value: str | None = None,
    new_value: str | None = None,
) -> int:
    """Append a hash-chained audit event and return its row id."""
    if not reason_for_change or not reason_for_change.strip():
        raise ValueError("ALCOA+ violation: reason_for_change is required.")

    row = conn.execute("SELECT entry_hash FROM audit_log ORDER BY id DESC LIMIT 1").fetchone()
    prev_hash = row["entry_hash"] if row else "GENESIS"
    ts = utc_now_iso()
    entry_hash = compute_entry_hash(
        timestamp_utc=ts,
        actor_username=actor_username,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        field_name=field_name,
        old_value=old_value,
        new_value=new_value,
        reason_for_change=reason_for_change.strip(),
        prev_hash=prev_hash,
    )
    cur = conn.execute(
        """
        INSERT INTO audit_log (
            timestamp_utc, actor_username, action, entity_type, entity_id,
            field_name, old_value, new_value, reason_for_change, prev_hash, entry_hash
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            ts, actor_username, action, entity_type, entity_id,
            field_name, old_value, new_value, reason_for_change.strip(), prev_hash, entry_hash,
        ),
    )
    return cur.lastrowid


def verify_audit_chain(conn: sqlite3.Connection) -> dict:
    """Walk audit_log from first to last row and verify SHA-256 hash chain integrity."""
    rows = conn.execute("SELECT * FROM audit_log ORDER BY id ASC").fetchall()
    expected_prev = "GENESIS"
    for r in rows:
        if r["prev_hash"] != expected_prev:
            return {"valid": False, "checked_rows": len(rows), "tampered_id": r["id"], "reason": "prev_hash_mismatch"}
        recomputed = compute_entry_hash(
            timestamp_utc=r["timestamp_utc"],
            actor_username=r["actor_username"],
            action=r["action"],
            entity_type=r["entity_type"],
            entity_id=r["entity_id"],
            field_name=r["field_name"],
            old_value=r["old_value"],
            new_value=r["new_value"],
            reason_for_change=r["reason_for_change"],
            prev_hash=r["prev_hash"],
        )
        if r["entry_hash"] != recomputed:
            return {"valid": False, "checked_rows": len(rows), "tampered_id": r["id"], "reason": "entry_hash_mismatch"}
        expected_prev = r["entry_hash"]
    return {"valid": True, "checked_rows": len(rows), "tampered_id": None, "reason": None}
