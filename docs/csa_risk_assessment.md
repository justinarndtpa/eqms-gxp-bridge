# FDA Computer Software Assurance (CSA) Risk Assessment

Following FDA CSA guidance, testing rigor scales with **patient safety / product quality / data integrity risk**:

| Function / URS | GxP Impact | CSA Risk | Testing Strategy |
|---|---|---|---|
| Audit trail immutability & tamper detection (`URS-001`, `URS-002`) | Direct ALCOA+ & 21 CFR § 11.10(e) | **High** | Automated scripted positive + negative DB trigger & tamper tests (`test_part11_audit.py`). |
| Electronic signatures & Segregation of Duties (`URS-003`, `URS-004`) | Direct 21 CFR § 11.50 / 11.200 | **High** | Automated scripted re-auth failure, valid hash-binding, and SoD `403` tests. |
| CAPA state machine & QA-signed closure (`URS-005`) | Direct Quality release/closure control | **High** | Automated scripted lifecycle & invalid-transition rejection tests (`test_workflow_sod.py`). |
| LIMS OOS idempotent ingestion (`URS-006`) | Prevents missed or duplicate Deviations | **High** | Automated scripted replay test asserting 1 Deviation created across retries. |
| DR backup/restore & RTO/RPO (`URS-009`) | Business continuity & record availability | **High** | Automated live backup/restore SHA-256 & RTO drill (`test_dr_recovery.py`). |
| Malformed payload DLQ routing (`URS-007`) | Operational observability; no bad data enters core | **Medium** | Automated negative payload test verifying `422` + DLQ persistence. |
| CSV pre-validation utility (`URS-008`) | Offline pre-flight helper before API load | **Medium** | Automated boundary test isolating invalid rows (`test_csv_prevalidator.py`). |
