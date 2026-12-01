"""CSA Tests for URS-006 & URS-007: LIMS->EtQ Idempotent Integration & Dead-Letter Queue."""
from tests.conftest import auth_headers


def test_idempotent_oos_ingestion(client):
    """URS-006: Retrying LIMS OOS webhook with same X-Idempotency-Key creates exactly one Deviation."""
    hdrs = {**auth_headers(client, "j_analyst", "AnalystPass!2026"), "X-Idempotency-Key": "lims-evt-001"}
    payload = {
        "instrument_id": "HPLC-04",
        "batch_lot": "LOT-2026-881",
        "severity": "MAJOR",
        "description": "Assay purity 94.1% below OOS limit 95.0%.",
    }
    first = client.post("/integrations/lims/oos", json=payload, headers=hdrs)
    assert first.status_code == 201
    assert first.json()["idempotent_replay"] is False

    retry = client.post("/integrations/lims/oos", json=payload, headers=hdrs)
    assert retry.status_code == 200
    assert retry.json()["idempotent_replay"] is True
    assert retry.json()["record_number"] == first.json()["record_number"]

    devs = client.get("/deviations", headers=hdrs).json()
    assert len(devs) == 1


def test_malformed_payload_routed_to_dlq(client):
    """URS-007: Malformed LIMS OOS payload returns 422 and is persisted to dead_letter_events."""
    analyst_hdrs = {**auth_headers(client, "j_analyst", "AnalystPass!2026"), "X-Idempotency-Key": "lims-bad-001"}
    bad_payload = {"instrument_id": "TOC-02", "batch_lot": "LOT-99", "severity": "INVALID_KEYWORD", "description": "bad"}
    resp = client.post("/integrations/lims/oos", json=bad_payload, headers=analyst_hdrs)
    assert resp.status_code == 422

    eng_hdrs = auth_headers(client, "j_engineer", "EngineerPass!2026")
    dlq = client.get("/compliance/dlq", headers=eng_hdrs).json()
    assert len(dlq) == 1
    assert dlq[0]["idempotency_key"] == "lims-bad-001"
    assert dlq[0]["status"] == "UNRESOLVED"
