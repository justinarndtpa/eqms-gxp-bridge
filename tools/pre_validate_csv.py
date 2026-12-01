"""Pre-validate bulk CAPA/Deviation CSV exports against EtQ-style keyword & user dictionaries.

Prevents native eQMS bulk-import rollbacks by isolating bad rows before API submission.
Usage: python -m tools.pre_validate_csv --csv data/sample_legacy_capas.csv
"""
import argparse
import csv
import json
from datetime import datetime
from pathlib import Path
from app.db import get_connection

REQUIRED_COLUMNS = {"record_number", "title", "owner_username", "severity", "created_at"}
VALID_SEVERITIES = {"MINOR", "MAJOR", "CRITICAL"}


def pre_validate_csv(csv_path: Path, valid_users: set[str] | None = None) -> tuple[list[dict], list[dict]]:
    """Return (valid_rows, rejected_rows_with_reasons) without halting on first error."""
    valid_rows: list[dict] = []
    rejected_rows: list[dict] = []

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        headers = set(reader.fieldnames or [])
        missing = REQUIRED_COLUMNS - headers
        if missing:
            raise ValueError(f"Missing required CSV columns: {sorted(missing)}")

        for row_num, row in enumerate(reader, start=2):
            errors: list[str] = []
            if not (row.get("record_number") or "").strip():
                errors.append("blank record_number")
            if not (row.get("title") or "").strip():
                errors.append("blank title")
            sev = (row.get("severity") or "").strip().upper()
            if sev not in VALID_SEVERITIES:
                errors.append(f"invalid severity '{row.get('severity')}' (expected {sorted(VALID_SEVERITIES)})")
            owner = (row.get("owner_username") or "").strip()
            if not owner:
                errors.append("blank owner_username")
            elif valid_users is not None and owner not in valid_users:
                errors.append(f"unknown owner_username '{owner}'")
            created_raw = (row.get("created_at") or "").strip()
            try:
                datetime.fromisoformat(created_raw.replace("Z", "+00:00"))
            except ValueError:
                errors.append(f"invalid ISO-8601 created_at '{created_raw}'")

            if errors:
                rejected_rows.append({"row_number": row_num, **row, "errors": "; ".join(errors)})
            else:
                valid_rows.append({**row, "severity": sev})

    return valid_rows, rejected_rows


def main():
    parser = argparse.ArgumentParser(description="Pre-validate legacy CSV before eQMS import")
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--db", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=Path("artifacts"))
    args = parser.parse_args()

    valid_users = None
    if args.db and args.db.exists():
        with get_connection(args.db) as conn:
            valid_users = {r["username"] for r in conn.execute("SELECT username FROM users WHERE is_active = 1")}

    valid, rejected = pre_validate_csv(args.csv, valid_users=valid_users)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "valid_rows.json").write_text(json.dumps(valid, indent=2), encoding="utf-8")
    if rejected:
        with (args.out_dir / "rejected_rows.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rejected[0].keys()))
            writer.writeheader()
            writer.writerows(rejected)
    print(f"Pre-validation complete: {len(valid)} valid, {len(rejected)} rejected.")


if __name__ == "__main__":
    main()
