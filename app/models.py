"""Pydantic v2 schemas and EtQ-style controlled keyword lists."""
from enum import Enum
from pydantic import BaseModel, Field


class Role(str, Enum):
    ANALYST = "ANALYST"
    ENGINEER = "ENGINEER"
    QA_APPROVER = "QA_APPROVER"
    ADMIN = "ADMIN"


class Severity(str, Enum):
    MINOR = "MINOR"
    MAJOR = "MAJOR"
    CRITICAL = "CRITICAL"


class CapaStatus(str, Enum):
    OPEN = "OPEN"
    INVESTIGATION = "INVESTIGATION"
    ACTION_COMPLETE = "ACTION_COMPLETE"
    EFFECTIVENESS_VERIFIED = "EFFECTIVENESS_VERIFIED"
    CLOSED = "CLOSED"


class SignatureMeaning(str, Enum):
    AUTHOR = "AUTHOR"
    REVIEWER = "REVIEWER"
    EXECUTOR = "EXECUTOR"
    QA_APPROVER = "QA_APPROVER"


class TokenRequest(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=4, max_length=128)


class LimsOosEvent(BaseModel):
    instrument_id: str = Field(min_length=2, max_length=64, examples=["HPLC-04"])
    batch_lot: str = Field(min_length=2, max_length=64, examples=["LOT-2026-881"])
    severity: Severity
    description: str = Field(min_length=5, max_length=2000)


class CapaCreate(BaseModel):
    deviation_id: int | None = None
    title: str = Field(min_length=3, max_length=200)
    owner_username: str = Field(min_length=2, max_length=64)
    reason_for_change: str = Field(min_length=3, max_length=500, default="Initial CAPA creation")


class CapaTransition(BaseModel):
    target_status: CapaStatus
    root_cause: str | None = None
    action_plan: str | None = None
    effectiveness_notes: str | None = None
    reason_for_change: str = Field(min_length=3, max_length=500)


class ESignRequest(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=4, max_length=128)
    meaning: SignatureMeaning
    reason_for_change: str = Field(min_length=3, max_length=500, default="21 CFR Part 11 electronic signature")
