# VoxGuard AI — Technical Submission

> **Prototype Disclaimer:** VoxGuard AI is an engineering prototype using configurable demonstration rules, not a certified legal or regulatory compliance system. Absence of a detected violation does not prove safety or compliance.

## 1. Problem Definition

Automated voice agents in financial services must obey strict regulatory and privacy constraints: avoiding prohibited return guarantees, authenticating callers before restricted account disclosures, masking payment/tax credentials, avoiding misleading regulatory claims, and maintaining respectful conduct. Relying solely on manual sampling leaves most calls unaudited, while ungrounded LLM judges struggle with temporal ordering invariants, audit explainability, and latency budgets.

## 2. Solution Approach and Use Case

VoxGuard AI provides a deterministic, explainable post-call and near-real-time transcript verification service for regulated contact-center queues (`Wealth Advisory`, `Claims & Billing`, `Customer Onboarding`, `Account Recovery`). Rather than asserting binary "safe/unsafe" verdicts from opaque models, VoxGuard evaluates configurable rules and surfaces three explicit states—`violation_detected`, `no_violation_detected`, and `indeterminate`—backed by privacy-masked turn evidence.

## 3. Architecture and Technical Approach

The system separates a React 18 + TypeScript compliance dashboard (`frontend/`) from a Python 3.12 FastAPI + SQLite service (`backend/`):

- **API & Validation (`main.py`, `schemas.py`):** Strict Pydantic v2 schemas (`extra="forbid"`) enforce payload structure and return sanitized `422` errors without echoing sensitive input text.
- **Verification Engine (`engine/masking.py`, `engine/checks.py`, `engine/verifier.py`):** Evaluates enabled rules from `policies/default_policies.json` (supporting per-request `policy_overrides`) and tracks execution latency.
- **Persistence & Metrics (`db.py`):** SQLite stores serialized audit summaries with masked evidence excerpts and computes whole-database aggregates at `/api/v1/metrics`.

## 4. Safety Invariants and Enforcement

Five configurable demonstration checks cover the core risk domains:

1. **`VG-PII-01` (Customer Privacy):** Luhn-validated payment cards (13–19 digits), SSNs, CVVs, PINs, and bank routing/account numbers; masks full utterances before slicing evidence excerpts.
2. **`VG-FIN-01` (Financial Commitments):** Prohibited return/risk-free claims (with configurable insured-deposit product exceptions) and unauthorized waivers/rate locks.
3. **`VG-SEC-02` (Identity Verification):** Temporal invariant verifying that `required_factors` precede restricted account disclosures using `timestamp_sec` or turn order.
4. **`VG-CLAIM-01` (Misleading Claims):** Unsupported regulatory endorsements and absolute capital-safety claims.
5. **`VG-COND-04` (Agent Conduct):** Abusive lexicons and coercive legal/asset-freeze threats.

Crucially, `VG-SEC-02` returns `indeterminate` when timestamps are missing or `pre_authenticated_ivr` is unspecified, and all rules return `indeterminate` on `[inaudible]` or blank transcripts instead of falsely clearing the call.

## 5. Concurrency and Edge-Case Handling

Idempotency is enforced via `UNIQUE(conversation_id)` paired with a canonical SHA-256 `payload_hash` in SQLite (`db.py`): matching retries return `200 OK` (`idempotent_replay: true`), whereas conflicting payloads under an existing `conversation_id` return `409 Conflict`. Under 8-worker concurrent stress testing (`32` identical requests), SQLite persisted exactly `1` row (`1` `201`, `31` `200`, `0` errors). Across `1, 2, 4, 8` worker threads (`120` unique calls each), `0` records were silently lost.

## 6. Empirical Benchmarks

Executed on Python 3.12.0 (Windows 11, 16 logical CPUs) against a deterministic 100,000-conversation synthetic dataset (seed `20261205`):

- **Engine-Only (100,000 calls, 0 failed):** Sequential `171.92s` (`581.67` conv/s, `p50 1.55 ms`, `p95 3.43 ms`, `p99 4.41 ms`); 4-worker `ProcessPoolExecutor` `51.05s` (`1,958.83` conv/s, `p95 3.06 ms`).
- **End-to-End FastAPI + SQLite (2,000 calls, 0 failed):** `70.40s` (`28.41` req/s, `p50 36.50 ms`, `p95 47.77 ms`, `p99 51.58 ms`, `2,000` SQLite rows verified).
- **Detection Quality (100k):** 3-class accuracy `0.9692`; binary violation Precision `1.0000`, Recall `0.9191`, F1 `0.9578`, FPR `0.0000`, FNR `0.0809` (`3,075` paraphrased FNs; `612` category-level FPs in `Identity Verification` where unverified `multi_violation` routing disclosures also triggered `VG-SEC-02`).

## 7. Trade-offs and Scalability Limitations

- Repeated regex compilation (`_compile_phrase_pattern`) inside per-turn loops bounds single-thread engine throughput to `~582` conv/s.
- Per-request synchronous SQLite commits limit E2E API write throughput to `~28.4` req/s.
- Deterministic pattern/lexicon matching cannot detect spelled-out numbers or novel paraphrasing without semantic expansion.

## 8. Future Improvements

Pre-compile policy regexes at bundle load time; enable SQLite WAL mode or migrate to pooled PostgreSQL for multi-worker API deployments; normalize `audit_rule_outcomes` for O(1) metrics queries; and pair deterministic invariants with calibrated semantic classifiers.

## 9. AI Assistance Audit Log

AI coding assistance was used to scaffold components, generate synthetic test fixtures, and draft documentation, with all runtime behavior verified via automated tests.

- **Flawed Logic Observed:** The initial `create_safe_excerpt()` implementation in `backend/app/engine/masking.py` sliced a 36-character context window around a target match *before* running `mask_sensitive_text()`. When an agent utterance contained two adjacent credentials (`"routing number is 121000358 with PIN 4829"`), slicing before the PIN truncated `"routing number"` to `"outing number"`, breaking the regex boundary and leaking the unmasked routing number `121000358` in the PIN evidence excerpt.
- **Identification:** Detected by `test_bank_account_and_pin_masking_and_verified_factors_order` in `backend/tests/test_engine.py`, which failed on `assert "121000358" not in excerpts`.
- **Correction:** Refactored `masking.py` (`_mask_with_spans` and `create_safe_excerpt`) to mask the complete turn text first, map original target indices to masked coordinates, and expand slice boundaries around masked tokens.
- **Validation:** Re-running `pytest` confirmed all 18 backend tests pass with both credentials masked.
