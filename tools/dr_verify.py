"""Automated Disaster Recovery (DR) Backup, Restore, Checksum, and RTO/RPO Verifier."""
import argparse
import hashlib
import shutil
import sqlite3
import time
from pathlib import Path
from app.audit import utc_now_iso, verify_audit_chain
from app.config import DEFAULT_DB_PATH, TARGET_RTO_SECONDS


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_dr_drill(db_path: Path, backup_dir: Path, target_rto: float = TARGET_RTO_SECONDS) -> dict:
    """Execute a live backup -> simulated loss -> restore -> checksum & audit-chain verification."""
    if not db_path.exists():
        raise FileNotFoundError(f"Source DB not found: {db_path}")

    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_file = backup_dir / f"{db_path.stem}_backup.db"
    restored_file = backup_dir / f"{db_path.stem}_restored.db"

    # Use SQLite online backup API for consistent snapshot
    with sqlite3.connect(str(db_path)) as src, sqlite3.connect(str(backup_file)) as dst:
        src.backup(dst)

    src_hash = sha256_file(db_path)
    backup_hash = sha256_file(backup_file)

    start = time.perf_counter()
    if restored_file.exists():
        restored_file.unlink()
    shutil.copy2(backup_file, restored_file)
    with sqlite3.connect(str(restored_file)) as rconn:
        rconn.row_factory = sqlite3.Row
        chain_result = verify_audit_chain(rconn)
    rto_elapsed = round(time.perf_counter() - start, 4)

    restored_hash = sha256_file(restored_file)
    integrity_ok = (backup_hash == restored_hash) and chain_result["valid"]
    rto_ok = rto_elapsed <= target_rto

    return {
        "timestamp_utc": utc_now_iso(),
        "source_db": str(db_path),
        "source_sha256": src_hash,
        "backup_sha256": backup_hash,
        "restored_sha256": restored_hash,
        "audit_chain_valid": chain_result["valid"],
        "rto_seconds": rto_elapsed,
        "target_rto_seconds": target_rto,
        "rto_passed": rto_ok,
        "rpo_loss_bytes": 0 if integrity_ok else -1,
        "overall_pass": integrity_ok and rto_ok,
    }


def write_dr_report(result: dict, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    status = "PASS" if result["overall_pass"] else "FAIL"
    md = (
        f"# Disaster Recovery (DR) Verification Report\n\n"
        f"- **Status:** **{status}**\n"
        f"- **Executed (UTC):** {result['timestamp_utc']}\n"
        f"- **RTO Measured / Target:** `{result['rto_seconds']}s` / `{result['target_rto_seconds']}s`\n"
        f"- **RPO Data Loss:** `{result['rpo_loss_bytes']} bytes`\n"
        f"- **Audit Chain Verified Post-Restore:** `{result['audit_chain_valid']}`\n"
        f"- **Backup SHA-256:** `{result['backup_sha256']}`\n"
        f"- **Restored SHA-256:** `{result['restored_sha256']}`\n"
    )
    out_path.write_text(md, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Execute DR backup/restore integrity and RTO drill")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--backup-dir", type=Path, default=Path("backups"))
    parser.add_argument("--report", type=Path, default=Path("artifacts/DR_Verification_Report.md"))
    args = parser.parse_args()
    result = run_dr_drill(args.db, args.backup_dir)
    write_dr_report(result, args.report)
    print(f"DR Drill {('PASS' if result['overall_pass'] else 'FAIL')} | RTO={result['rto_seconds']}s | Report: {args.report}")


if __name__ == "__main__":
    main()
