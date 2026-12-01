"""CSA Test for URS-009: Automated DR Backup/Restore Checksum & RTO Verification."""
from tests.conftest import auth_headers
from tools.dr_verify import run_dr_drill


def test_backup_restore_checksum_and_rto(client, db_path, tmp_path):
    """URS-009: Online backup and restore completes within RTO with 0 bytes lost and valid audit chain."""
    hdrs = auth_headers(client, "j_engineer", "EngineerPass!2026")
    client.post("/capas", json={"title": "DR Drill Record", "owner_username": "j_engineer"}, headers=hdrs)

    result = run_dr_drill(db_path, tmp_path / "backups", target_rto=5.0)
    assert result["overall_pass"] is True
    assert result["rto_passed"] is True
    assert result["audit_chain_valid"] is True
    assert result["rpo_loss_bytes"] == 0
    assert result["backup_sha256"] == result["restored_sha256"]
