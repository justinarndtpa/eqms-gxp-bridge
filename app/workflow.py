"""CAPA state machine and record hashing for 21 CFR Part 11 signatures."""
import hashlib
import sqlite3
from fastapi import HTTPException, status
from app.audit import log_audit_event, utc_now_iso
from app.models import CapaStatus, CapaTransition

ALLOWED_TRANSITIONS: dict[str, str] = {
    CapaStatus.OPEN.value: CapaStatus.INVESTIGATION.value,
    CapaStatus.INVESTIGATION.value: CapaStatus.ACTION_COMPLETE.value,
    CapaStatus.ACTION_COMPLETE.value: CapaStatus.EFFECTIVENESS_VERIFIED.value,
    CapaStatus.EFFECTIVENESS_VERIFIED.value: CapaStatus.CLOSED.value,
}


def compute_record_version_hash(capa: sqlite3.Row) -> str:
    """Compute SHA-256 snapshot of a CAPA record for binding an e-signature."""
    canonical = "|".join([
        capa["record_number"],
        capa["title"],
        capa["root_cause"] or "",
        capa["action_plan"] or "",
        capa["owner_username"],
        capa["status"],
        capa["effectiveness_notes"] or "",
    ])
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def transition_capa(
    conn: sqlite3.Connection,
    *,
    capa_id: int,
    req: CapaTransition,
    actor_username: str,
) -> sqlite3.Row:
    """Validate and execute a CAPA lifecycle state transition with full audit trail."""
    capa = conn.execute("SELECT * FROM capas WHERE id = ?", (capa_id,)).fetchone()
    if not capa:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CAPA not found")

    current = capa["status"]
    target = req.target_status.value
    if ALLOWED_TRANSITIONS.get(current) != target:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Invalid CAPA transition {current} -> {target}. Expected {ALLOWED_TRANSITIONS.get(current)}.",
        )

    root_cause = req.root_cause if req.root_cause is not None else capa["root_cause"]
    action_plan = req.action_plan if req.action_plan is not None else capa["action_plan"]
    effectiveness_notes = req.effectiveness_notes if req.effectiveness_notes is not None else capa["effectiveness_notes"]

    if target == CapaStatus.ACTION_COMPLETE.value and (not root_cause or not action_plan):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="root_cause and action_plan are required before ACTION_COMPLETE.",
        )
    if target == CapaStatus.EFFECTIVENESS_VERIFIED.value and not effectiveness_notes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="effectiveness_notes are required before EFFECTIVENESS_VERIFIED.",
        )
    if target == CapaStatus.CLOSED.value:
        qa_sig = conn.execute(
            "SELECT id FROM electronic_signatures WHERE entity_type = 'CAPA' AND entity_id = ? AND meaning = 'QA_APPROVER'",
            (capa_id,),
        ).fetchone()
        if not qa_sig:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot close CAPA without a 21 CFR Part 11 QA_APPROVER electronic signature.",
            )

    closed_at = utc_now_iso() if target == CapaStatus.CLOSED.value else capa["closed_at"]
    conn.execute(
        """
        UPDATE capas
        SET status = ?, root_cause = ?, action_plan = ?, effectiveness_notes = ?, closed_at = ?
        WHERE id = ?
        """,
        (target, root_cause, action_plan, effectiveness_notes, closed_at, capa_id),
    )
    log_audit_event(
        conn,
        actor_username=actor_username,
        action="TRANSITION",
        entity_type="CAPA",
        entity_id=capa_id,
        field_name="status",
        old_value=current,
        new_value=target,
        reason_for_change=req.reason_for_change,
    )
    return conn.execute("SELECT * FROM capas WHERE id = ?", (capa_id,)).fetchone()
