"""CSA Tests for URS-004 & URS-005: CAPA State Machine & Segregation of Duties."""
from tests.conftest import auth_headers


def test_sod_blocks_self_approval(client):
    """URS-004: CAPA owner cannot sign as QA_APPROVER to approve/close their own CAPA."""
    eng_hdrs = auth_headers(client, "j_engineer", "EngineerPass!2026")
    capa_id = client.post("/capas", json={"title": "SoD Check", "owner_username": "j_engineer"}, headers=eng_hdrs).json()["id"]

    resp = client.post(
        f"/capas/{capa_id}/esign",
        json={"username": "j_engineer", "password": "EngineerPass!2026", "meaning": "QA_APPROVER"},
        headers=eng_hdrs,
    )
    assert resp.status_code == 403


def test_invalid_state_transition_rejected(client):
    """URS-005: CAPA cannot skip lifecycle phases or close without QA_APPROVER e-signature."""
    eng_hdrs = auth_headers(client, "j_engineer", "EngineerPass!2026")
    qa_hdrs = auth_headers(client, "qa_lead", "QaApproverPass!2026")
    capa_id = client.post("/capas", json={"title": "Full Lifecycle", "owner_username": "j_engineer"}, headers=eng_hdrs).json()["id"]

    skip = client.patch(
        f"/capas/{capa_id}/transition",
        json={"target_status": "CLOSED", "reason_for_change": "Attempt skip"},
        headers=qa_hdrs,
    )
    assert skip.status_code == 409

    # Walk valid lifecycle
    assert client.patch(f"/capas/{capa_id}/transition", json={"target_status": "INVESTIGATION", "reason_for_change": "Start RCA"}, headers=eng_hdrs).status_code == 200
    assert client.patch(
        f"/capas/{capa_id}/transition",
        json={"target_status": "ACTION_COMPLETE", "root_cause": "Worn seal", "action_plan": "Replace seal", "reason_for_change": "Action done"},
        headers=eng_hdrs,
    ).status_code == 200
    assert client.patch(
        f"/capas/{capa_id}/transition",
        json={"target_status": "EFFECTIVENESS_VERIFIED", "effectiveness_notes": "30-day run zero leaks", "reason_for_change": "Verified"},
        headers=qa_hdrs,
    ).status_code == 200

    # Cannot close before QA e-signature
    no_sig = client.patch(f"/capas/{capa_id}/transition", json={"target_status": "CLOSED", "reason_for_change": "Close"}, headers=qa_hdrs)
    assert no_sig.status_code == 409

    # QA signs & closes
    assert client.post(
        f"/capas/{capa_id}/esign",
        json={"username": "qa_lead", "password": "QaApproverPass!2026", "meaning": "QA_APPROVER"},
        headers=qa_hdrs,
    ).status_code == 200
    closed = client.patch(f"/capas/{capa_id}/transition", json={"target_status": "CLOSED", "reason_for_change": "QA approved closure"}, headers=qa_hdrs)
    assert closed.status_code == 200
    assert closed.json()["status"] == "CLOSED"
