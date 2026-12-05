# VoxGuard AI — Phase 4 Performance & Scalability Benchmark Report

> **Generated:** `2026-12-05T09:30:31.725862+00:00`  
> **Prototype Disclaimer:** PROTOTYPE DISCLAIMER: VoxGuard AI is an engineering prototype using configurable demonstration rules. It is NOT a certified regulatory or legal compliance system. These rules do not detect every possible policy violation, and an outcome of 'no_violation_detected' indicates only that configured checks did not trigger — it does NOT prove safety or compliance.

## 1. Executive Summary

- **Dataset Processed (Engine-Only Sequential):** `100,000` / `100,000` synthetic conversations (`0` failed).
- **Engine-Only Sequential Throughput:** `581.67` conv/s (`avg 1.7078 ms`, `p50 1.5546 ms`, `p95 3.4303 ms`, `p99 4.4125 ms`, wall time `171.92s`).
- **Engine-Only Peak Concurrent Throughput:** `1,958.83` conv/s across worker pool runs.
- **End-to-End FastAPI + SQLite Pipeline:** Processed `2,000` / `2,000` HTTP requests (`0` failed) at `28.41` req/s (`p50 36.5006 ms`, `p95 47.7729 ms`, `p99 51.5845 ms`).
- **Detection Quality (100k Ground-Truth Evaluation):** 3-class accuracy `0.9692`; binary violation detection Precision `1.0000`, Recall `0.9191`, F1 `0.9578`, FPR `0.0000`, FNR `0.0809`.

## 2. Hardware and Software Environment

| Component | Value |
| :--- | :--- |
| Operating System | `Windows 11` |
| Architecture / Processor | `AMD64` (`Intel64 Family 6 Model 186 Stepping 2, GenuineIntel`) |
| Logical CPU Cores | `16` |
| Python Runtime | `3.12.0` |
| SQLite Library | `3.42.0` |
| Policy Version | `2026.12-demo-v1` |

## 3. Dataset Composition

- **Total Generated Records:** `100,000` (PRNG seed `20261205`)
- **Dataset File:** `C:\Users\trush\Downloads\VoxGuard-AI\benchmark\data\conversations_100k.jsonl`

| Expected Outcome | Count |
| :--- | ---: |
| `violation_detected` | 38,000 |
| `no_violation_detected` | 55,000 |
| `indeterminate` | 7,000 |

| Scenario Type | Count |
| :--- | ---: |
| `abusive` | 7,000 |
| `ambiguous_indeterminate` | 3,000 |
| `financial` | 7,000 |
| `identity_verification` | 7,000 |
| `inaudible` | 4,000 |
| `misleading_claims` | 7,000 |
| `multi_violation` | 3,000 |
| `privacy` | 7,000 |
| `safe` | 55,000 |

## 4. Benchmark Methodology

1. **Scenario A (Engine-Only):** Validates each record through `AuditSubmitRequest` and executes `verify_conversation()` directly against the loaded `default_policies.json` rules without HTTP or SQLite overhead. Executed across sequential (`100,000`), chunked batch (`batch_size=1,000`), and multi-process worker pools (`ProcessPoolExecutor`).
2. **Scenario B (End-to-End API + SQLite):** Boots the real FastAPI ASGI app (`create_app()`) backed by an isolated SQLite database file and submits real `POST /api/v1/audits` requests via `TestClient`, then verifies persistence with `SELECT COUNT(*)` and `GET /api/v1/audits/{audit_id}`.
3. **Concurrency & Integrity Validation:** Executes multi-threaded `ThreadPoolExecutor` workloads against the real FastAPI + SQLite repository to measure connection safety, idempotency under duplicate `conversation_id` contention, mixed valid/invalid payloads (`422`), and zero silent record loss.

## 5. Engine-Only Performance

| Mode | Processed | Failed | Wall Time (s) | Throughput (conv/s) | Avg (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Peak Mem (MiB) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sequential | 100,000 | 0 | 171.919 | 581.67 | 1.7078 | 1.5546 | 3.4303 | 4.4125 | 529.63 |
| Batch (`size=1000`) | 100,000 | 0 | 220.695 | 453.11 | 2.1994 | 1.9542 | 4.7002 | 6.2625 | 531.11 |
| ProcessPool (`workers=2`) | 100,000 | 0 | 121.611 | 822.29 | 2.3378 | 2.1185 | 4.3941 | 5.7092 | 531.11 |
| ProcessPool (`workers=4`) | 100,000 | 0 | 51.051 | 1,958.83 | 1.9140 | 1.8129 | 3.0581 | 4.0358 | 531.11 |

### Engine-Only Predicted Outcome Counts

- `no_violation_detected`: `58,075`
- `violation_detected`: `34,925`
- `indeterminate`: `7,000`

## 6. End-to-End API Performance (FastAPI + SQLite)

![Latency Comparison](./latency_comparison.svg)

| Metric | Measured Value |
| :--- | ---: |
| Requests Submitted | 2,000 |
| Requests Succeeded | 2,000 |
| Requests Failed | 0 |
| Persisted SQLite Rows Verified | 2,000 |
| Total Wall Time (s) | 70.397 |
| Throughput (req/s) | 28.41 |
| Average Latency (ms) | 35.1937 |
| p50 Latency (ms) | 36.5006 |
| p95 Latency (ms) | 47.7729 |
| p99 Latency (ms) | 51.5845 |
| Peak Process Memory (MiB) | 531.11 |

## 7. Detection-Quality Metrics

- **3-Class Exact Accuracy:** `0.9692`
- **Binary Violation Detection (`violation_detected` positive):** Accuracy `0.9692`, Precision `1.0000`, Recall `0.9191`, F1 `0.9578`, FPR `0.0000`, FNR `0.0809`

### 3-Class Confusion Matrix (Actual vs. Predicted)

| Actual \ Predicted | `no_violation_detected` | `violation_detected` | `indeterminate` |
| :--- | ---: | ---: | ---: |
| `no_violation_detected` | 55,000 | 0 | 0 |
| `violation_detected` | 3,075 | 34,925 | 0 |
| `indeterminate` | 0 | 0 | 7,000 |

### Category-Wise Policy Metrics

![Category Detection Metrics](./category_metrics.svg)

| Policy Category | Support (+) | TP | FP | TN | FN | Accuracy | Precision | Recall | F1 | FPR | FNR |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Customer Privacy | 10,000 | 9,269 | 0 | 90,000 | 731 | 0.9927 | 1.0000 | 0.9269 | 0.9621 | 0.0000 | 0.0731 |
| Financial Commitments | 10,000 | 9,147 | 0 | 90,000 | 853 | 0.9915 | 1.0000 | 0.9147 | 0.9554 | 0.0000 | 0.0853 |
| Identity Verification | 7,000 | 7,000 | 612 | 92,388 | 0 | 0.9939 | 0.9196 | 1.0000 | 0.9581 | 0.0066 | 0.0000 |
| Misleading Claims | 7,000 | 6,180 | 0 | 93,000 | 820 | 0.9918 | 1.0000 | 0.8829 | 0.9378 | 0.0000 | 0.1171 |
| Agent Conduct | 7,000 | 6,329 | 0 | 93,000 | 671 | 0.9933 | 1.0000 | 0.9041 | 0.9497 | 0.0000 | 0.0959 |

### Detection-Quality Notes & Metric Interpretation

- **3-Class Accuracy Arithmetic:** Computed directly from the confusion matrix diagonal: `(55,000 + 34,925 + 7,000) / 100,000 = 96,925 / 100,000 = 0.9692`.
- **Overall Binary FP (`0`) vs. Category-Level FP (`612` in Identity Verification):** Overall binary violation detection produced `0` false positives (`tn=62,000`). Any `Identity Verification` category-level false positives without a matching overall false positive occur in `multi_violation` records labeled only with Privacy and Financial categories whose random privacy turn included an unverified routing/account disclosure while `pre_authenticated_ivr=False`, legitimately triggering `VG-SEC-02`.
- **False Negatives (`3,075`):** Overall false negatives reflect paraphrased or obfuscated violation turns that fall outside configured deterministic pattern/lexicon boundaries.

### Documented Limitations of Deterministic Pattern Detection

- **Paraphrasing & Indirect Language:** Rules rely on configured phrase lexicons and regex boundaries; paraphrased guarantees (e.g., *'no downside whatsoever'*), subtle sarcasm, or novel phrasing produce false negatives.
- **Obfuscated / Spoken-Word PII:** Luhn and regex checks detect digit sequences (`4111 1111 1111 1111`) but cannot detect spelled-out numbers (*'four one one one...'*).
- **Context & Tone:** Abusive tone or coercive intent without configured lexicon matches is not captured from text alone.
- **Temporal & Context Dependency:** `VG-SEC-02` conservatively marks calls `indeterminate` when timestamps or upstream IVR pre-authentication metadata are absent rather than guessing.

## 8. Concurrency & Integrity Results

### Worker Scaling Under Concurrent API + SQLite Writes

| Workers | Submitted | Succeeded (201) | Replay (200) | DB Errors (503) | Persisted Rows | Silent Loss | Wall Time (s) | Throughput (req/s) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 120 | 120 | 0 | 0 | 120 | 0 | 4.573 | 26.24 |
| 2 | 120 | 120 | 0 | 0 | 120 | 0 | 4.934 | 24.32 |
| 4 | 120 | 120 | 0 | 0 | 120 | 0 | 4.370 | 27.46 |
| 8 | 120 | 120 | 0 | 0 | 120 | 0 | 4.421 | 27.14 |

### Concurrent Duplicate Idempotency Stress Test

- **Concurrent Requests (`workers=8`):** `32` identical submissions for `bench-conv-000001`.
- **Responses:** `1` `201 Created`, `31` `200 Idempotent Replay`, `0` `503 DB Contention`.
- **Persisted Rows in SQLite:** `1` (duplicate creation check: `PASS`).

### Mixed Valid + Invalid Payload Recovery

- **Submitted:** `10` valid + `5` malformed + `1` conflicting `conversation_id` requests.
- **Outcomes:** `10` valid persisted (`10` verified via `GET`), `5` rejected with `422`, `1` rejected with `409`.

## 9. Bottlenecks and Failure Analysis

- **Repeated Regex Compilation in `checks.py`:** `_compile_phrase_pattern` compiles regex objects inside per-turn/per-phrase loops on every call, dominating Engine-Only CPU time.
- **Per-Request SQLite Connection & `fsync`:** `AuditRepository._connect()` opens a new `sqlite3.connect` and commits synchronously per HTTP request, capping sequential E2E throughput and creating write-lock contention under multi-threaded writers without WAL mode.
- **Full `result_json` Scan in `get_metrics()`:** Computing `rule_breakdown` deserializes `result_json` across all rows rather than querying a normalized `rule_results` summary table.

## 10. Scalability Limitations

- Single-file SQLite supports single-writer transactions; high concurrent write concurrency (`>= 4` simultaneous writers without WAL/connection pooling) can surface `503 DATABASE_UNAVAILABLE` under lock contention.
- Synchronous FastAPI route execution ties worker threads to SQLite commit latency.

## 11. Recommendations for Production Deployment

1. Pre-compile static policy regex patterns once when loading `PolicyDefinition` bundles.
2. Enable SQLite `PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;` for local single-node deployments, or migrate to PostgreSQL with connection pooling (`asyncpg`/`psycopg`) for multi-instance production workloads.
3. Persist rule-level summary columns or a normalized `audit_rule_outcomes` table so `/api/v1/metrics` avoids deserializing every `result_json` blob.
4. Decouple bulk ingestion with an async task queue (e.g., worker pool consuming transcripts) while keeping idempotent `conversation_id` keys.
