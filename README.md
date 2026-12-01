# eqms-gxp-bridge

[![FDA CSA Validation & DR CI](https://github.com/justinarndtpa/eqms-gxp-bridge/actions/workflows/csa-ci.yml/badge.svg)](https://github.com/justinarndtpa/eqms-gxp-bridge/actions/workflows/csa-ci.yml)

**EtQ-patterned GxP Quality Integration & CSA Assurance Bridge:** automates LIMS → eQMS OOS intake, 21 CFR Part 11 audit trails & e-signatures, CSV pre-validation, automated FDA CSA traceability evidence, and Disaster Recovery (RTO/RPO) verification in **Python + FastAPI + SQL**.

## Architecture

```mermaid
flowchart LR
    LIMS["LIMS / QC OOS Events"] -->|REST + X-Idempotency-Key| API["FastAPI eQMS Core"]
    CSV["Legacy CSVs"] --> VAL["pre_validate_csv.py"] -->|Clean JSON| API
    VAL -->|Bad Rows| DLQ["Dead-Letter Queue"]
    API --> WF["CAPA Workflow + SoD + Part 11 E-Sign"]
    WF --> DB["SQLite Ledger + SHA-256 Audit Chain"]
    DB --> CSA["generate_csa_pack.py (pytest -> RTM)"]
    DB --> DR["dr_verify.py (Backup/Restore/RTO)"]
```

## 30-Second Proof Map
- **LIMS → EtQ Idempotent Integration & DLQ:** [`app/main.py`](app/main.py)
- **Immutable SHA-256 Audit Trail & DB Triggers:** [`app/audit.py`](app/audit.py), [`app/db.py`](app/db.py)
- **21 CFR Part 11 Re-Auth & Segregation of Duties:** [`app/security.py`](app/security.py), [`app/workflow.py`](app/workflow.py)
- **Automated FDA CSA Traceability Matrix:** [`artifacts/CSA_Traceability_Matrix.md`](artifacts/CSA_Traceability_Matrix.md)
- **Live DR Backup/Restore RTO Report:** [`artifacts/DR_Verification_Report.md`](artifacts/DR_Verification_Report.md)
- **Architecture & Compliance Docs:** [`docs/architecture.md`](docs/architecture.md), [`docs/urs_frs.md`](docs/urs_frs.md), [`docs/csa_risk_assessment.md`](docs/csa_risk_assessment.md), [`docs/dr_runbook.md`](docs/dr_runbook.md)

## Quickstart

```bash
pip install -e ".[dev]"

# 1. Run all CSA validation tests & regenerate Traceability Matrix
python scripts/generate_csa_pack.py

# 2. Run CSV pre-validator on sample legacy CAPA export
python -m tools.pre_validate_csv --csv data/sample_legacy_capas.csv

# 3. Start the API locally
uvicorn app.main:app --reload
```
