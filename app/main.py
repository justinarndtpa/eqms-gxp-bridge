"""FastAPI application: EtQ-patterned eQMS core + LIMS integration + Part 11 controls."""
import json
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from app.audit import log_audit_event, utc_now_iso, verify_audit_chain
from app.db import get_connection, init_db
from app.models import CapaCreate, CapaTransition, ESignRequest, LimsOosEvent, Role, TokenRequest
from app.security import create_access_token, get_current_user, require_roles, verify_password, verify_reauth_and_sod
from app.workflow import compute_record_version_hash, transition_capa


def create_app(db_path=None) -> FastAPI:
    """Create FastAPI app bound to a specific SQLite DB path (supports isolated testing)."""

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        init_db(db_path)
        yield

    app = FastAPI(
        title="GxP Quality Integration & Assurance Bridge",
        version="0.1.0",
        description="EtQ-patterned eQMS REST integration, 21 CFR Part 11 audit/e-sign, and CSA assurance bridge.",
        lifespan=lifespan,
    )

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/auth/token")
    def login(req: TokenRequest):
        with get_connection(db_path) as conn:
            user = conn.execute(
                "SELECT * FROM users WHERE username = ? AND is_active = 1", (req.username,)
            ).fetchone()
            if not user or not verify_password(req.password, user["password_hash"]):
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
            return {"access_token": create_access_token(user["username"], user["role"]), "token_type": "bearer"}

    @app.post("/integrations/lims/oos", status_code=status.HTTP_201_CREATED)
    async def ingest_lims_oos(
        request: Request,
        x_idempotency_key: str | None = Header(default=None),
        user: dict = Depends(require_roles(Role.ANALYST, Role.ENGINEER, Role.ADMIN)),
    ):
        if not x_idempotency_key:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="X-Idempotency-Key header is required")

        raw_bytes = await request.body()
        raw_text = raw_bytes.decode("utf-8", errors="replace")

        with get_connection(db_path) as conn:
            existing = conn.execute(
                "SELECT response_status, response_body FROM idempotency_keys WHERE idempotency_key = ?",
                (x_idempotency_key,),
            ).fetchone()
            if existing:
                return JSONResponse(
                    status_code=existing["response_status"],
                    content=json.loads(existing["response_body"]),
                )

            try:
                event = LimsOosEvent.model_validate_json(raw_bytes)
            except ValidationError as exc:
                conn.execute(
                    """
                    INSERT INTO dead_letter_events (source_system, idempotency_key, raw_payload, error_reason, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    ("LIMS", x_idempotency_key, raw_text, exc.json(), utc_now_iso()),
                )
                conn.commit()
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Malformed LIMS OOS payload logged to dead_letter_events",
                ) from exc

            seq = conn.execute("SELECT COUNT(*) AS c FROM deviations").fetchone()["c"] + 1
            rec_num = f"DEV-2026-{seq:04d}"
            cur = conn.execute(
                """
                INSERT INTO deviations (
                    record_number, source_system, instrument_id, batch_lot,
                    severity, status, description, created_by, created_at
                ) VALUES (?, 'LIMS', ?, ?, ?, 'OPEN', ?, ?, ?)
                """,
                (rec_num, event.instrument_id, event.batch_lot, event.severity.value, event.description, user["sub"], utc_now_iso()),
            )
            dev_id = cur.lastrowid
            log_audit_event(
                conn,
                actor_username=user["sub"],
                action="CREATE",
                entity_type="DEVIATION",
                entity_id=dev_id,
                new_value=rec_num,
                reason_for_change="Automated LIMS OOS webhook ingestion",
            )
            body = {"id": dev_id, "record_number": rec_num, "status": "OPEN", "idempotent_replay": False}
            cached_body = {**body, "idempotent_replay": True}
            conn.execute(
                "INSERT INTO idempotency_keys (idempotency_key, response_status, response_body, created_at) VALUES (?, ?, ?, ?)",
                (x_idempotency_key, status.HTTP_200_OK, json.dumps(cached_body), utc_now_iso()),
            )
            conn.commit()
            return body

    @app.get("/deviations")
    def list_deviations(_user: dict = Depends(get_current_user)):
        with get_connection(db_path) as conn:
            rows = conn.execute("SELECT * FROM deviations ORDER BY id DESC").fetchall()
            return [dict(r) for r in rows]

    @app.post("/capas", status_code=status.HTTP_201_CREATED)
    def create_capa(req: CapaCreate, user: dict = Depends(require_roles(Role.ANALYST, Role.ENGINEER, Role.ADMIN))):
        with get_connection(db_path) as conn:
            owner = conn.execute("SELECT username FROM users WHERE username = ? AND is_active = 1", (req.owner_username,)).fetchone()
            if not owner:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CAPA owner user not found")

            seq = conn.execute("SELECT COUNT(*) AS c FROM capas").fetchone()["c"] + 1
            rec_num = f"CAPA-2026-{seq:04d}"
            cur = conn.execute(
                """
                INSERT INTO capas (record_number, deviation_id, title, owner_username, status, created_at)
                VALUES (?, ?, ?, ?, 'OPEN', ?)
                """,
                (rec_num, req.deviation_id, req.title, req.owner_username, utc_now_iso()),
            )
            capa_id = cur.lastrowid
            log_audit_event(
                conn,
                actor_username=user["sub"],
                action="CREATE",
                entity_type="CAPA",
                entity_id=capa_id,
                new_value=rec_num,
                reason_for_change=req.reason_for_change,
            )
            conn.commit()
            return dict(conn.execute("SELECT * FROM capas WHERE id = ?", (capa_id,)).fetchone())

    @app.patch("/capas/{capa_id}/transition")
    def advance_capa(
        capa_id: int,
        req: CapaTransition,
        user: dict = Depends(require_roles(Role.ENGINEER, Role.QA_APPROVER, Role.ADMIN)),
    ):
        with get_connection(db_path) as conn:
            updated = transition_capa(conn, capa_id=capa_id, req=req, actor_username=user["sub"])
            conn.commit()
            return dict(updated)

    @app.post("/capas/{capa_id}/esign")
    def esign_capa(capa_id: int, req: ESignRequest, user: dict = Depends(get_current_user)):
        with get_connection(db_path) as conn:
            capa = conn.execute("SELECT * FROM capas WHERE id = ?", (capa_id,)).fetchone()
            if not capa:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CAPA not found")

            verify_reauth_and_sod(
                conn,
                token_username=user["sub"],
                esign_username=req.username,
                esign_password=req.password,
                meaning=req.meaning,
                capa_owner_username=capa["owner_username"],
            )
            version_hash = compute_record_version_hash(capa)
            cur = conn.execute(
                """
                INSERT INTO electronic_signatures (
                    entity_type, entity_id, record_version_hash, signer_username, meaning, signed_at
                ) VALUES ('CAPA', ?, ?, ?, ?, ?)
                """,
                (capa_id, version_hash, req.username, req.meaning.value, utc_now_iso()),
            )
            log_audit_event(
                conn,
                actor_username=req.username,
                action="ESIGN",
                entity_type="CAPA",
                entity_id=capa_id,
                field_name="meaning",
                new_value=req.meaning.value,
                reason_for_change=req.reason_for_change,
            )
            conn.commit()
            return {
                "signature_id": cur.lastrowid,
                "entity_id": capa_id,
                "meaning": req.meaning.value,
                "record_version_hash": version_hash,
            }

    @app.get("/compliance/audit-verify")
    def audit_verify(_user: dict = Depends(require_roles(Role.QA_APPROVER, Role.ADMIN))):
        with get_connection(db_path) as conn:
            return verify_audit_chain(conn)

    @app.get("/compliance/dlq")
    def list_dlq(_user: dict = Depends(require_roles(Role.ENGINEER, Role.ADMIN))):
        with get_connection(db_path) as conn:
            rows = conn.execute("SELECT * FROM dead_letter_events ORDER BY id DESC").fetchall()
            return [dict(r) for r in rows]

    return app


app = create_app()
