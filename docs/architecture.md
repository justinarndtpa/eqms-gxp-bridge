# Architecture Decision Records (ADRs)

## ADR-001: Configure Inside eQMS Designer vs. Build External Services
- **Context:** In an EtQ Reliance environment, modifying core vendor behavior or writing heavy custom code inside the eQMS complicates platform upgrades and increases validation scope.
- **Decision:** Keep form layouts, approval routing, and standard CAPA/Deviation states inside native **EtQ Reliance Designer** configuration. Build external **Python / FastAPI / SQL** services *only* for cross-system integration (LIMS/ERP webhooks), pre-validation of bulk migrations, cryptographic audit verification, and automated CSA/DR harnesses.
- **Consequence:** Platform upgrades remain low-risk while integrations are independently versioned, tested, and Change-Controlled.

## ADR-002: Idempotent Webhook Ingestion + Dead-Letter Queue
- **Context:** Lab systems (LIMS) retry failed HTTP webhooks on transient network timeouts, which can create duplicate Deviations in Quality systems.
- **Decision:** Require `X-Idempotency-Key` on `POST /integrations/lims/oos` and persist malformed payloads (`422`) to `dead_letter_events` rather than silently dropping them.
- **Consequence:** Zero duplicate Deviations on retry and full QA/IT visibility into failed integration payloads.

## ADR-003: Database-Level Immutability + SHA-256 Hash Chaining
- **Context:** 21 CFR Part 11 (§ 11.10(e)) and ALCOA+ require tamper-evident, computer-generated audit trails.
- **Decision:** Enforce `BEFORE UPDATE` and `BEFORE DELETE` SQL triggers on `audit_log` and `electronic_signatures`, and chain every audit row via `prev_hash -> entry_hash` (SHA-256).
- **Consequence:** Application bugs cannot alter history, and any raw storage tampering is immediately detected by `verify_audit_chain()`.
