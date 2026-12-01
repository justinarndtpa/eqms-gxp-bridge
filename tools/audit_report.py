"""Automated SQL + Python Audit-Trail, RBAC, and Segregation of Duties Reporter."""
import argparse
import json
from pathlib import Path
from app.audit import verify_audit_chain
from app.db import get_connection


def generate_compliance_report(db_path: Path | None = None) -> dict:
    """Query SQLite ledger for chain integrity, SoD violations, DLQ count, and active RBAC roles."""
    with get_connection(db_path) as conn:
        chain = verify_audit_chain(conn)
        sod_conflicts = conn.execute(
            """
            SELECT c.id AS capa_id, c.record_number, c.owner_username, e.signer_username
            FROM capas c
            JOIN electronic_signatures e
              ON e.entity_type = 'CAPA' AND e.entity_id = c.id AND e.meaning = 'QA_APPROVER'
            WHERE c.owner_username = e.signer_username
            """
        ).fetchall()
        dlq_open = conn.execute(
            "SELECT COUNT(*) AS c FROM dead_letter_events WHERE status = 'UNRESOLVED'"
        ).fetchone()["c"]
        role_counts = {
            r["role"]: r["c"]
            for r in conn.execute("SELECT role, COUNT(*) AS c FROM users WHERE is_active = 1 GROUP BY role")
        }
    return {
        "audit_chain": chain,
        "sod_violations": [dict(r) for r in sod_conflicts],
        "unresolved_dlq_events": dlq_open,
        "active_users_by_role": role_counts,
    }


def main():
    parser = argparse.ArgumentParser(description="Run automated GxP compliance & audit-trail report")
    parser.add_argument("--db", type=Path, default=None)
    args = parser.parse_args()
    print(json.dumps(generate_compliance_report(args.db), indent=2))


if __name__ == "__main__":
    main()
