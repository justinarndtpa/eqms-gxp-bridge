# Disaster Recovery (DR) & Business Continuity Runbook

## 1. Recovery Objectives
- **RPO (Recovery Point Objective):** `0 bytes` for committed SQLite transactions (via SQLite Online Backup API).
- **RTO (Recovery Time Objective):** `<= 5.0 seconds` for local/containerized database restore and audit-chain verification.

## 2. Automated Verification Procedure
Run:
```bash
python -m tools.dr_verify --db eqms.db --backup-dir backups --report artifacts/DR_Verification_Report.md
```

## 3. Manual / Paper-Fallback Continuity (GxP Operational Procedure)
If the eQMS integration service experiences an unplanned outage exceeding RTO:
1. QC analysts log OOS events on controlled paper Deviation intake forms (per site SOP).
2. Integration team preserves inbound LIMS payloads and replays them using their original `X-Idempotency-Key` once restored.
3. QA runs `python -m tools.audit_report` post-recovery to verify SHA-256 chain integrity and zero SoD anomalies.
