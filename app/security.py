"""Authentication, RBAC, 21 CFR Part 11 re-authentication, and Segregation of Duties."""
import base64
import hashlib
import hmac
import json
import os
import sqlite3
import time
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from app.config import SECRET_KEY, TOKEN_TTL_SECONDS
from app.models import Role, SignatureMeaning

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Hash password with PBKDF2-HMAC-SHA256 and a random 16-byte salt."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify plaintext password against stored PBKDF2 hash."""
    try:
        salt_hex, digest_hex = stored_hash.split("$", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return hmac.compare_digest(actual, expected)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def create_access_token(username: str, role: str) -> str:
    """Create an HMAC-SHA256 signed JWT."""
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    payload = _b64url(json.dumps({
        "sub": username,
        "role": role,
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }).encode("utf-8"))
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = _b64url(hmac.new(SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def decode_access_token(token: str) -> dict:
    """Verify signature and expiration of an HMAC-SHA256 JWT."""
    try:
        header, payload, sig = token.split(".")
        signing_input = f"{header}.{payload}".encode("ascii")
        expected_sig = _b64url(hmac.new(SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expected_sig):
            raise ValueError("Invalid token signature")
        data = json.loads(_b64url_decode(payload))
        if data.get("exp", 0) < int(time.time()):
            raise ValueError("Token expired")
        return data
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Invalid token: {exc}") from exc


def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict:
    """FastAPI dependency returning authenticated user claims."""
    if creds is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    return decode_access_token(creds.credentials)


def require_roles(*allowed: Role):
    """Dependency factory enforcing RBAC roles."""
    allowed_values = {r.value for r in allowed}

    def _checker(user: dict = Depends(get_current_user)) -> dict:
        if user.get("role") not in allowed_values:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.get('role')}' lacks permission; requires {sorted(allowed_values)}",
            )
        return user

    return _checker


def verify_reauth_and_sod(
    conn: sqlite3.Connection,
    *,
    token_username: str,
    esign_username: str,
    esign_password: str,
    meaning: SignatureMeaning,
    capa_owner_username: str,
) -> sqlite3.Row:
    """Enforce 21 CFR Part 11 re-authentication and Segregation of Duties (SoD)."""
    if token_username != esign_username:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="21 CFR Part 11 violation: signer must match authenticated session user.",
        )
    user = conn.execute("SELECT * FROM users WHERE username = ? AND is_active = 1", (esign_username,)).fetchone()
    if not user or not verify_password(esign_password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="21 CFR Part 11 re-authentication failed.",
        )
    if meaning == SignatureMeaning.QA_APPROVER:
        if user["role"] not in (Role.QA_APPROVER.value, Role.ADMIN.value):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only QA_APPROVER can sign as QA_APPROVER.")
        if esign_username == capa_owner_username:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Segregation of Duties violation: CAPA owner cannot QA-approve their own CAPA.",
            )
    return user
