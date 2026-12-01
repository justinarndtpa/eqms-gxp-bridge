"""Isolated SQLite + FastAPI TestClient fixtures for automated CSA validation."""
import sqlite3
import pytest
from fastapi.testclient import TestClient
from app.audit import utc_now_iso
from app.db import get_connection, init_db
from app.main import create_app
from app.security import hash_password

TEST_USERS = [
    ("j_analyst", "AnalystPass!2026", "ANALYST"),
    ("j_engineer", "EngineerPass!2026", "ENGINEER"),
    ("qa_lead", "QaApproverPass!2026", "QA_APPROVER"),
]


@pytest.fixture()
def db_path(tmp_path):
    path = tmp_path / "test_eqms.db"
    init_db(path)
    with get_connection(path) as conn:
        for uname, pw, role in TEST_USERS:
            conn.execute(
                "INSERT INTO users (username, password_hash, role, is_active, created_at) VALUES (?, ?, ?, 1, ?)",
                (uname, hash_password(pw), role, utc_now_iso()),
            )
        conn.commit()
    return path


@pytest.fixture()
def client(db_path):
    app = create_app(db_path=db_path)
    with TestClient(app) as c:
        yield c


def auth_headers(client: TestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/auth/token", json={"username": username, "password": password})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
