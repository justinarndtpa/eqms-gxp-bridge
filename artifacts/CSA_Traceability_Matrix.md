# FDA CSA Requirements Traceability Matrix (Auto-Generated)

- **Generated (UTC):** `2026-12-01T16:58:18Z`
- **Overall Suite Status:** `PASS`

| URS ID | CSA Risk | Requirement | Test Case | Status | Time (s) |
|---|---|---|---|---|---|
| `URS-001` | High (Scripted) | Immutable audit trail on create/update; DB triggers block edits | `test_audit_trail_created_and_immutable` | **PASS** | 0.244 |
| `URS-002` | High (Scripted) | SHA-256 hash-chain detects raw storage tampering | `test_tamper_detection_catches_modified_hash` | **PASS** | 0.254 |
| `URS-003` | High (Scripted) | 21 CFR Part 11 e-signature requires re-authentication & record hash | `test_esign_requires_valid_password_reauth` | **PASS** | 0.316 |
| `URS-004` | High (Scripted) | Segregation of Duties blocks CAPA owner from QA approval | `test_sod_blocks_self_approval` | **PASS** | 0.263 |
| `URS-005` | High (Scripted) | CAPA state machine blocks skipped phases or unsigned closure | `test_invalid_state_transition_rejected` | **PASS** | 0.357 |
| `URS-006` | High (Scripted) | LIMS OOS webhook enforces idempotency (zero duplicate Deviations) | `test_idempotent_oos_ingestion` | **PASS** | 0.239 |
| `URS-007` | Medium (Scripted) | Malformed LIMS payload rejected (422) and logged to DLQ | `test_malformed_payload_routed_to_dlq` | **PASS** | 0.261 |
| `URS-008` | Medium (Auto) | CSV pre-validator isolates bad keyword/date/user rows | `test_prevalidator_isolates_bad_rows` | **PASS** | 0.096 |
| `URS-009` | High (Scripted) | DR backup/restore meets RTO with 100% SHA-256 & chain integrity | `test_backup_restore_checksum_and_rto` | **PASS** | 0.260 |
