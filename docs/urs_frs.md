# User & Functional Requirements Specification (URS / FRS)

| URS ID | Requirement | FRS Implementation |
|---|---|---|
| **URS-001** | All GxP record creations, transitions, and signatures must generate an immutable audit trail with actor, UTC timestamp, old/new values, and reason for change. | `app/audit.py::log_audit_event` + SQL `BEFORE UPDATE/DELETE` triggers in `app/db.py`. |
| **URS-002** | The system must detect any unauthorized modification of historical audit records. | SHA-256 `prev_hash -> entry_hash` chaining verified by `verify_audit_chain()`. |
| **URS-003** | Electronic signatures must require password re-authentication and bind signer, meaning, timestamp, and record version hash. | `POST /capas/{id}/esign` + `verify_reauth_and_sod()` + `compute_record_version_hash()`. |
| **URS-004** | Segregation of Duties: the CAPA owner/executor cannot QA-approve or close their own CAPA. | `verify_reauth_and_sod()` returns `403 Forbidden` when `meaning == QA_APPROVER` and `signer == owner_username`. |
| **URS-005** | CAPAs must follow a controlled lifecycle (`OPEN -> INVESTIGATION -> ACTION_COMPLETE -> EFFECTIVENESS_VERIFIED -> CLOSED`) and require QA e-signature before closure. | `app/workflow.py::transition_capa()`. |
| **URS-006** | Inbound LIMS OOS events must create Deviations idempotently without duplicates on retry. | `POST /integrations/lims/oos` + `idempotency_keys` table. |
| **URS-007** | Malformed inbound integration payloads must be rejected and retained for triage. | `dead_letter_events` table + `GET /compliance/dlq`. |
| **URS-008** | Bulk CSV migrations must be pre-validated against controlled dictionaries without halting on the first bad row. | `tools/pre_validate_csv.py`. |
| **URS-009** | Disaster Recovery backups must restore within target RTO (`<= 5.0s` local) with zero data loss and intact audit chains. | `tools/dr_verify.py`. |
