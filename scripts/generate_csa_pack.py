"""Run pytest with JUnit XML output and generate a live FDA CSA Traceability Matrix."""
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URS_MAP = [
    ("URS-001", "High (Scripted)", "Immutable audit trail on create/update; DB triggers block edits", "test_audit_trail_created_and_immutable"),
    ("URS-002", "High (Scripted)", "SHA-256 hash-chain detects raw storage tampering", "test_tamper_detection_catches_modified_hash"),
    ("URS-003", "High (Scripted)", "21 CFR Part 11 e-signature requires re-authentication & record hash", "test_esign_requires_valid_password_reauth"),
    ("URS-004", "High (Scripted)", "Segregation of Duties blocks CAPA owner from QA approval", "test_sod_blocks_self_approval"),
    ("URS-005", "High (Scripted)", "CAPA state machine blocks skipped phases or unsigned closure", "test_invalid_state_transition_rejected"),
    ("URS-006", "High (Scripted)", "LIMS OOS webhook enforces idempotency (zero duplicate Deviations)", "test_idempotent_oos_ingestion"),
    ("URS-007", "Medium (Scripted)", "Malformed LIMS payload rejected (422) and logged to DLQ", "test_malformed_payload_routed_to_dlq"),
    ("URS-008", "Medium (Auto)", "CSV pre-validator isolates bad keyword/date/user rows", "test_prevalidator_isolates_bad_rows"),
    ("URS-009", "High (Scripted)", "DR backup/restore meets RTO with 100% SHA-256 & chain integrity", "test_backup_restore_checksum_and_rto"),
]


def main():
    artifacts = ROOT / "artifacts"
    artifacts.mkdir(exist_ok=True)
    xml_path = artifacts / "csa_junit.xml"
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-v", f"--junitxml={xml_path}"],
        cwd=ROOT,
        check=False,
    )

    tree = ET.parse(xml_path)
    results = {}
    for tc in tree.findall(".//testcase"):
        failed = tc.find("failure") is not None or tc.find("error") is not None
        results[tc.attrib["name"]] = ("FAIL" if failed else "PASS", tc.attrib.get("time", "0"))

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines = [
        "# FDA CSA Requirements Traceability Matrix (Auto-Generated)",
        "",
        f"- **Generated (UTC):** `{now}`",
        f"- **Overall Suite Status:** `{'PASS' if proc.returncode == 0 else 'FAIL'}`",
        "",
        "| URS ID | CSA Risk | Requirement | Test Case | Status | Time (s) |",
        "|---|---|---|---|---|---|",
    ]
    for urs_id, risk, desc, test_name in URS_MAP:
        status, elapsed = results.get(test_name, ("NOT_RUN", "-"))
        lines.append(f"| `{urs_id}` | {risk} | {desc} | `{test_name}` | **{status}** | {elapsed} |")

    out_md = artifacts / "CSA_Traceability_Matrix.md"
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Generated {out_md}")
    sys.exit(proc.returncode)


if __name__ == "__main__":
    main()
