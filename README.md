# `eqms-gxp-bridge`

[![FDA CSA Validation & DR CI](https://github.com/justinarndtpa/eqms-gxp-bridge/actions/workflows/csa-ci.yml/badge.svg)](https://github.com/justinarndtpa/eqms-gxp-bridge/actions/workflows/csa-ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![21 CFR Part 11](https://img.shields.io/badge/compliance-21%20CFR%20Part%2011%20%7C%20ALCOA%2B%20%7C%20FDA%20CSA-0f766e)

**An EtQ-patterned GxP Quality Integration & Assurance Bridge built in Python, FastAPI, and SQL.**
It automates the five highest-friction operational bottlenecks in biopharma/CDMO Quality Systems—**LIMS → eQMS ingestion**, **bulk CSV master-data hygiene**, **21 CFR Part 11 audit-trail & Segregation of Duties enforcement**, **automated FDA CSA traceability**, and **Disaster Recovery (RTO/RPO) verification**.

---

## Why This Exists

In multi-client CDMOs and GxP manufacturing environments, Quality applications (such as **EtQ Reliance**, **LIMS**, and **ERP/SAP**) often operate as disconnected islands:
1. **Manual LIMS → eQMS handoffs** cause delayed Deviation/CAPA creation and transcription errors.
2. **Brittle bulk CSV imports** fail or roll back on a single unmapped keyword, bad date, or inactive user.
3. **Manual audit-trail & RBAC reviews** burn QA/IT hours proving ALCOA+ and Segregation of Duties before audits.
4. **Heavyweight CSV screenshot packs** bottleneck minor eQMS upgrades instead of applying risk-based **FDA CSA**.
5. **Unproven Disaster Recovery** leaves teams unable to demonstrate clean restore integrity within **RTO/RPO**.

`eqms-gxp-bridge` solves all five in one cohesive, test-verified architecture.

---

## System Architecture

```mermaid
flowchart TB
    subgraph Sources["Upstream Lab & Legacy Sources"]
        LIMS["LIMS / QC Instruments (HPLC, TOC, LabX)"]
        CSV["Legacy / Master Data CSVs"]
    end

    subgraph PreVal["1. Pre-Validation & Ingestion Layer"]
        VAL["tools/pre_validate_csv.py"]
        IDEM["X-Idempotency-Key Guard"]
        DLQ["dead_letter_events (DLQ)"]
    end

    subgraph Core["2. eQMS Core API (FastAPI)"]
        API["REST Endpoints (JWT + RBAC)"]
        WF["CAPA State Machine"]
        ESIG["21 CFR Part 11 E-Sign (Re-Auth + SoD)"]
    end

    subgraph Data["3. Relational Ledger (SQLite / SQL)"]
        TABLES["deviations | capas | users"]
        AUDIT["Immutable SHA-256 Hash-Chained audit_log"]
    end

    subgraph Assurance["4. Automated CSA & DR Evidence"]
        CSA["scripts/generate_csa_pack.py (pytest -> RTM)"]
        REP["tools/audit_report.py (SQL SoD & Chain Check)"]
        DR["tools/dr_verify.py (Backup / Restore / RTO)"]
    end

    LIMS -->|POST /integrations/lims/oos| IDEM
    CSV --> VAL -->|Valid JSON| IDEM
    VAL -->|Bad Rows| DLQ
    IDEM -->|New Event| API
    IDEM -->|Malformed 422| DLQ
    API --> WF --> TABLES
    API --> ESIG --> AUDIT
    WF --> AUDIT
    TABLES --> REP
    AUDIT --> REP
    Core --> CSA
    Data --> DR
```

---

## 30-Second Proof Map

| Capability | Problem Solved | Implementation | Live Evidence |
|---|---|---|---|
| **Idempotent LIMS → eQMS Webhook** | Zero duplicate Deviations on retry; malformed payloads never lost | [`app/main.py`](app/main.py), [`app/models.py`](app/models.py) | `URS-006`, `URS-007` |
| **21 CFR Part 11 Audit Trail** | DB `BEFORE UPDATE/DELETE` triggers + SHA-256 `prev_hash -> entry_hash` chain | [`app/db.py`](app/db.py), [`app/audit.py`](app/audit.py) | `URS-001`, `URS-002` |
| **E-Signature & Segregation of Duties** | Password re-auth + record-hash binding; CAPA owner blocked from QA approval | [`app/security.py`](app/security.py), [`app/workflow.py`](app/workflow.py) | `URS-003`, `URS-004`, `URS-005` |
| **CSV Bulk Pre-Validator** | Isolates bad keywords, dates, & unknown users with exact Excel row numbers | [`tools/pre_validate_csv.py`](tools/pre_validate_csv.py) | `URS-008` |
| **Automated FDA CSA Traceability** | `pytest` JUnit XML auto-generates live URS → Risk → Test evidence on CI | [`scripts/generate_csa_pack.py`](scripts/generate_csa_pack.py) | [`CSA_Traceability_Matrix.md`](artifacts/CSA_Traceability_Matrix.md) |
| **DR Backup / Restore / RTO Drill** | Online `sqlite3.backup()`, SHA-256 verification, & post-restore chain check | [`tools/dr_verify.py`](tools/dr_verify.py) | [`DR_Verification_Report.md`](artifacts/DR_Verification_Report.md) |

---

## API Endpoints

| Method & Path | Role | Purpose |
|---|---|---|
| `POST /auth/token` | Public | Issue HMAC-SHA256 JWT access token |
| `POST /integrations/lims/oos` | `ANALYST`, `ENGINEER`, `ADMIN` | Idempotent LIMS OOS webhook (`X-Idempotency-Key` required; `422` routed to DLQ) |
| `GET /deviations` | Authenticated | List Deviations |
| `POST /capas` | `ANALYST`, `ENGINEER`, `ADMIN` | Create CAPA with `CREATE` audit trail |
| `PATCH /capas/{id}/transition` | `ENGINEER`, `QA_APPROVER`, `ADMIN` | Advance CAPA (`OPEN → INVESTIGATION → ACTION_COMPLETE → EFFECTIVENESS_VERIFIED → CLOSED`) |
| `POST /capas/{id}/esign` | Authenticated + Password Re-Auth | 21 CFR § 11.50/11.200 signature with SoD enforcement |
| `GET /compliance/audit-verify` | `QA_APPROVER`, `ADMIN` | Verify full SHA-256 `audit_log` hash chain |
| `GET /compliance/dlq` | `ENGINEER`, `ADMIN` | Inspect unresolved integration failures |

---

## Quickstart

```bash
# 1. Install package + test dependencies
pip install -e ".[dev]"

# 2. Run all 9 automated CSA validation tests & regenerate the Traceability Matrix
python scripts/generate_csa_pack.py

# 3. Pre-validate the sample legacy CAPA CSV (2 valid, 2 isolated with exact row errors)
python -m tools.pre_validate_csv --csv data/sample_legacy_capas.csv

# 4. Run the API locally (interactive Swagger UI at http://127.0.0.1:8000/docs)
uvicorn app.main:app --reload
```

---

## Architecture & Compliance Documentation
- **Architecture Decision Records (ADRs):** [`docs/architecture.md`](docs/architecture.md) — why native eQMS configuration vs. external microservices, idempotency, and DB-level immutability
- **Requirements (URS / FRS):** [`docs/urs_frs.md`](docs/urs_frs.md)
- **FDA CSA Risk Assessment:** [`docs/csa_risk_assessment.md`](docs/csa_risk_assessment.md)
- **Disaster Recovery Runbook:** [`docs/dr_runbook.md`](docs/dr_runbook.md)
