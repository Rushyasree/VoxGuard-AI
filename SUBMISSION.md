Submission Header: PS4 — AI Voice Agent Safety & Invariant Verification
Candidate Name: Teliki Rushya Sree
Institution & Roll Identifier: VIT-AP University | 23BCE9562
GitHub Repository Link: https://github.com/Rushyasree/VoxGuard-AI
Target Commit Hash: Supplied in coordinator submission metadata after final approved commit

## 1. Problem Definition

Autonomous voice agents in financial services must follow strict regulatory and privacy constraints. At 100,000 daily calls, manual sampling misses most interactions. Systems must detect prohibited financial commitments, verify caller identity before restricted disclosures, mask sensitive credentials, prevent misleading claims, and catch abusive conduct with low latency and explainable evidence rather than opaque verdicts.

## 2. Solution Approach with usecase

VoxGuard AI audits voice transcripts deterministically:

1. An analyst submits a transcript and metadata (`conversation_id`, `agent_id`, `queue`, `channel`, turn timestamps) to FastAPI.
2. Pydantic schemas validate inputs.
3. The safety engine evaluates configured policies and masks sensitive tokens before storing excerpts.
4. Each rule returns `detected`, `not_detected`, or `indeterminate`; the overall outcome is `violation_detected`, `no_violation_detected`, or `indeterminate` (noting `no_violation_detected` does not prove safety).
5. Results persist to SQLite and render in the React dashboard.

We chose deterministic rules over LLM judges for predictable latency and clear attribution, trading paraphrase recall for auditability.

## 3. User Interface Design

The React dashboard includes six pages: **Overview** (live `/api/v1/metrics` KPIs, daily UTC chart, rule breakdown, recent audits), **Call Audits** (`/api/v1/audits` list and synthetic submission form), **Violation Details** (`/api/v1/audits/{audit_id}` masked excerpts and rule results), **Policy Rules** (read-only `/api/v1/policies`), **Audit Reports** (live CSV/JSON exports), and **Settings** (read-only `/health` runtime status).

## 4. System Architecture & Technical Approach

The frontend uses React, Vite, TypeScript, Tailwind CSS, and Lucide icons via Vite proxy (`/api`, `/health`). The backend uses Python 3.12, FastAPI, Pydantic v2, and SQLite.

The modular engine (`backend/app/engine/`) evaluates five configurable policies (`default_policies.json`): **Customer Data Privacy (`VG-PII-01`)** (Luhn PANs, SSNs, CVVs, PINs, bank accounts), **Unauthorized Financial Commitments (`VG-FIN-01`)** (return guarantees and waivers, with insured-deposit exceptions), **Identity Verification (`VG-SEC-02`)** (verification factors before restricted disclosures), **Misleading or Unsupported Claims (`VG-CLAIM-01`)**, and **Abusive or Inappropriate Agent Responses (`VG-COND-04`)**. No ML or LLM classifier is used.

## 5. Invariants, Concurrency & Edge Conditions

`db.py` enforces `UNIQUE(conversation_id)` with canonical SHA-256 `payload_hash`: `201 Created` on new calls, `200 OK` (`idempotent_replay: true`) on identical retries, and `409 Conflict` on mismatched payloads. Under 8-worker concurrency (`32` duplicate requests), SQLite persisted `1` row (`1` `201`, `31` `200`, `0` errors). `masking.py` masks full turns before slicing excerpts; `logging_utils.py` omits transcripts/PII. Missing timestamps, unspecified `pre_authenticated_ivr`, or `[inaudible]`/blank turns return `indeterminate`. Invalid payloads return `422`; DB failures return `503`.

## 6. Empirical Benchmarks & Performance Metrics

Benchmarked on Python 3.12.0 (Windows 11, 16 CPUs) using 100,000 synthetic conversations (`seed=20261205`; synthetic inputs do not establish real-world accuracy):

- **Engine-Only (100,000, 0 failed):** Sequential `171.9192s`, `581.67` conv/s, avg `1.7078 ms`, p50 `1.5546 ms`, p95 `3.4303 ms`, p99 `4.4125 ms`. `ProcessPoolExecutor` (4 workers): `51.0508s`, `1,958.83` conv/s, p50 `1.8129 ms`, p95 `3.0581 ms`, p99 `4.0358 ms`.
- **End-to-End API (2,000 HTTP requests, FastAPI + SQLite, 0 failed):** `70.3973s`, `28.41` req/s, avg `35.1937 ms`, p50 `36.5006 ms`, p95 `47.7729 ms`, p99 `51.5845 ms`, `2,000` persisted.
- **Detection Quality (100,000):** 3-class accuracy `96.92%`; binary precision `100%`, recall `91.91%`, F1 `95.78%`, FPR `0%`, FNR `8.09%`. `Identity Verification` category-level attribution had `612` FPs (`multi_violation` calls with unverified routing disclosures), while overall binary FP was `0`.

## 7. Trade-Off Analysis & Scalability Limits

Deterministic rules are explainable and fast to test, but miss paraphrased/spelled-out violations (`3,075` FNs). Process pools scale engine throughput with IPC overhead, whereas end-to-end API throughput (`28.41` req/s) is bottlenecked by synchronous SQLite commits and repeated regex compilation. Future 10x improvements: pre-compile regexes, move to pooled PostgreSQL, add async message queues and distributed workers, evaluate semantic models, and add monitoring/alerting.

## 8. AI Assistance Audit Log

- **ChatGPT** provided technical guidance, debugging assistance, documentation, and development support.
- **Google Antigravity** provided the AI-assisted development environment for code inspection, implementation support, and testing workflows.
- **Observed Bug & Fix:** In `backend/app/engine/masking.py`, `create_safe_excerpt()` initially sliced a 36-character window before masking, truncating `"routing number"` in `"routing number is 121000358 with PIN 4829"` and leaking unmasked digits alongside verified-factor ordering checks. Diagnosed via inspection and `test_bank_account_and_pin_masking_and_verified_factors_order`, fixed by masking full turns before slicing, and verified by passing pytest runs.
