"""CSA Tests for URS-001, URS-002, URS-003: 21 CFR Part 11 Audit Trail & E-Signatures."""
import sqlite3
import pytest
from app.audit import verify_audit_chain
from app.db import get_connection
from tests.conftest import auth_headers


def test_audit_trail_created_and_immutable(client, db_path):
    """URS-001: CAPA creation writes an immutable audit log entry; UPDATE/DELETE blocked by DB triggers."""
    hdrs = auth_headers(client, "j_engineer", "EngineerPass!2026")
    resp = client.post("/capas", json={"title": "Fix HPLC-04 column flush SOP", "owner_username": "j_engineer"}, headers=hdrs)
    assert resp.status_code == 201

    with get_connection(db_path) as conn:
        chain = verify_audit_chain(conn)
        assert chain["valid"] is True
        assert chain["checked_rows"] == 1

        with pytest.raises(sqlite3.DatabaseError, match="UPDATE prohibited"):
            conn.execute("UPDATE audit_log SET new_value = 'TAMPERED' WHERE id = 1")
        with pytest.raises(sqlite3.DatabaseError, match="DELETE prohibited"):
            conn.execute("DELETE FROM audit_log WHERE id = 1")


def test_tamper_detection_catches_modified_hash(client, db_path):
    """URS-002: Dropping triggers to simulate raw storage tampering is caught by SHA-256 chain verification."""
    hdrs = auth_headers(client, "j_engineer", "EngineerPass!2026")
    client.post("/capas", json={"title": "CAPA A", "owner_username": "j_engineer"}, headers=hdrs)
    client.post("/capas", json={"title": "CAPA B", "owner_username": "j_engineer"}, headers=hdrs)

    with get_connection(db_path) as conn:
        conn.execute("DROP TRIGGER trg_audit_log_no_update")
        conn.execute("UPDATE audit_log SET reason_for_change = 'Silent edit' WHERE id = 1")
        conn.commit()
        result = verify_audit_chain(conn)
        assert result["valid"] is False
        assert result["tampered_id"] == 1
        assert result["reason"] == "entry_hash_mismatch"


def test_esign_requires_valid_password_reauth(client):
    """URS-003: 21 CFR Part 11 e-signature rejects wrong password and binds record_version_hash on success."""
    eng_hdrs = auth_headers(client, "j_engineer", "EngineerPass!2026")
    capa_id = client.post("/capas", json={"title": "Test E-Sign", "owner_username": "j_engineer"}, headers=eng_hdrs).json()["id"]

    bad = client.post(
        f"/capas/{capa_id}/esign",
        json={"username": "j_engineer", "password": "WrongPassword!", "meaning": "AUTHOR"},
        headers=eng_hdrs,
    )
    assert bad.status_code == 401

    ok = client.post(
        f"/capas/{capa_id}/esign",
        json={"username": "j_engineer", "password": "EngineerPass!2026", "meaning": "AUTHOR"},
        headers=eng_hdrs,
    )
    assert ok.status_code == 200
    assert len(ok.json()["record_version_hash"]) == 64
