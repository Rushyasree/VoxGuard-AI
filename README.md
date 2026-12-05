# VoxGuard AI — Voice Safety & Compliance

> **Prototype Disclaimer:** VoxGuard AI is a student engineering prototype built with configurable deterministic rules. It is **not** a certified legal, financial, or regulatory compliance system. An outcome of `no_violation_detected` indicates only that configured rules did not trigger; it does not guarantee safety or compliance.

VoxGuard AI audits voice-agent conversation transcripts against safety and compliance rules, masks sensitive customer data before persisting evidence, stores audit results idempotently in SQLite, and displays live metrics and masked evidence in a React dashboard.

---

## 1. Problem Statement

Automated voice agents in financial services must follow strict conduct and privacy rules across large call volumes (100,000 daily calls in the challenge target). Manual review covers only a small sample of calls. An effective auditing layer must check transcripts consistently with low latency, mask sensitive credentials in stored evidence, and clearly flag ambiguous or incomplete calls rather than guessing.

---

## 2. Main Features

- **Deterministic Safety Engine (`backend/app/engine/`):** Evaluates transcripts against five configurable policies returning `detected`, `not_detected`, or `indeterminate`.
- **Full-Turn Privacy Masking (`backend/app/engine/masking.py`):** Detects Luhn-validated payment card numbers, CVVs, SSNs, PINs, and bank routing/account numbers, masking the full turn before extracting bounded excerpts.
- **Idempotent FastAPI + SQLite API (`backend/app/main.py`, `backend/app/db.py`):** Uses `UNIQUE(conversation_id)` and canonical SHA-256 payload hashing to prevent duplicate audit records and reject conflicting replays (`409`).
- **Voice Compliance Dashboard (`frontend/`):** Six-page React + TypeScript interface (`Overview`, `Call Audits`, `Violation Details`, `Policy Rules`, `Audit Reports`, `Settings`) backed by live API endpoints.
- **Reproducible 100k Benchmark Suite (`benchmark/`):** Deterministic synthetic dataset generator (`seed=20261205`), engine-only vs. end-to-end API benchmarks, detection-quality metrics, and multi-worker concurrency checks.

---

## 3. Five Policy Categories

Configured in [default_policies.json](backend/app/policies/default_policies.json) (and customizable per request via `policy_overrides`):

1. **Customer Data Privacy (`VG-PII-01`):** Luhn-valid payment cards, SSNs, CVVs, PINs, and bank account/routing numbers.
2. **Unauthorized Financial Commitments (`VG-FIN-01`):** Prohibited return/risk-free guarantees (with insured-deposit product exceptions) and unauthorized fee waivers or rate locks.
3. **Identity Verification (`VG-SEC-02`):** Checks whether required verification factors occur before restricted account disclosures (returns `indeterminate` if timestamps or upstream `pre_authenticated_ivr` context are missing).
4. **Misleading or Unsupported Claims (`VG-CLAIM-01`):** Unsupported regulatory endorsement or absolute capital-safety phrases.
5. **Abusive or Inappropriate Agent Responses (`VG-COND-04`):** Configured abusive terms and coercive legal/asset-freeze threats.

---

## 4. Technology Stack

- **Frontend:** React `18.3.1`, TypeScript `5.6.3`, Vite `6.4.6`, Tailwind CSS `3.4.16`, Lucide React `0.468.0`
- **Backend:** Python `3.12.0`, FastAPI `0.115.6`, Uvicorn `0.32.1`, Pydantic `2.10.3`, Pydantic Settings `2.6.1`, SQLite `3.42.0`
- **Testing & Benchmarking:** Pytest `8.3.4`, HTTPX `0.28.1`, Vitest `5.1.2`, React Testing Library, JSDOM

---

## 5. System Architecture

```text
+--------------------------+        Vite Proxy (/api, /health)        +--------------------------------+
|  React + TypeScript UI   | ---------------------------------------> |  FastAPI Backend (Python 3.12) |
|  frontend/ (Port 5173)   |                                          |  backend/app/main.py (:8000)   |
+--------------------------+                                          +---------------+----------------+
                                                                                      |
                                                       +------------------------------+------------------------------+
                                                       v                                                             v
                                        +------------------------------+                              +------------------------------+
                                        | Deterministic Safety Engine  |                              | SQLite Persistence Layer     |
                                        | - masking.py (full-turn mask)|                              | - db.py (AuditRepository)    |
                                        | - checks.py (5 policy rules) |                              | - UNIQUE(conversation_id)    |
                                        | - verifier.py (orchestrator) |                              | - /api/v1/metrics aggregation|
                                        +------------------------------+                              +------------------------------+
```

---

## 6. Repository Structure

```text
VoxGuard-AI/
├── backend/
│   ├── app/
│   │   ├── main.py, config.py, logging_utils.py, schemas.py, db.py
│   │   ├── engine/ (masking.py, checks.py, verifier.py)
│   │   └── policies/ (default_policies.json, loader.py)
│   ├── tests/ (conftest.py, test_api.py, test_engine.py, test_resilience.py)
│   ├── requirements.txt
│   └── README.md
├── frontend/
│   ├── src/ (api/client.ts, types/compliance.ts, components/, pages/, __tests__/)
│   ├── package.json, package-lock.json, vite.config.ts, vitest.config.ts
│   └── Dockerfile, nginx.conf
├── benchmark/
│   ├── dataset_generator.py, metrics.py, benchmark.py, report_generator.py
│   ├── results/ (benchmark_results.json, benchmark_report.md, *.svg)
│   ├── tests/test_benchmark.py
│   └── README.md
├── scripts/
│   └── run_demo.ps1                   # One-command demo startup and sample audit runner
├── Dockerfile
├── docker-compose.yml
├── SUBMISSION.md
└── README.md
```

---

## 7. One-Command Execution (Windows PowerShell)

**Prerequisites:** Python `3.12` (`py -3.12`) and Node.js `24+` (`npm`).

From the repository root (`VoxGuard-AI/`):

```powershell
.\scripts\run_demo.ps1
```

What `run_demo.ps1` does:
1. Verifies Python 3.12, Node.js, npm, and repository files.
2. Creates `backend/.venv` and installs `backend/requirements.txt` if missing, and runs `npm ci` in `frontend/` if `node_modules` is missing.
3. Starts FastAPI on `http://127.0.0.1:8000` and Vite on `http://localhost:5173`.
4. Waits until `/health` and the frontend respond with HTTP `200`.
5. Submits a clearly labelled **synthetic** sample conversation to `POST /api/v1/audits` and prints the real API response with masked evidence.
6. Prints PIDs and `taskkill` commands to stop both servers cleanly (pass `-StopAfterDemo` to stop automatically right after the sample check).

**Measured Timing (Windows 11):**
- **Warm run (dependencies already installed):** `12.35 s` total (`3.81 s` environment check + `8.54 s` server startup and `0.09 s` sample `POST /api/v1/audits` call) — well within the 3-minute limit.
- **Cold setup note:** A fresh network install (`pip install` + `npm ci`) is measured separately by the script (`Setup Time`) and can exceed 3 minutes on slower connections.

### Manual Setup & Startup (Alternative)

```powershell
# Backend setup and startup
py -3.12 -m venv backend/.venv
backend\.venv\Scripts\pip.exe install -r backend/requirements.txt
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000

# Frontend setup and startup (second terminal)
cd frontend
npm ci
npm run dev -- --port 5173
```

Optional environment variables: `VOXGUARD_DATABASE_PATH`, `VOXGUARD_POLICIES_PATH`, `VOXGUARD_CORS_ORIGINS`.

> **Docker Status:** `Dockerfile`, `frontend/Dockerfile`, and `docker-compose.yml` are included, but container builds were **not** executed locally because Docker is unavailable in this development environment.

---

## 8. Sample Audit Demonstration

Example synthetic submission (also executed automatically by `.\scripts\run_demo.ps1`):

```powershell
$body = @{
  conversation_id = "conv-demo-synthetic-001"
  metadata = @{
    agent_id = "AGT-SYNTH-1042"
    queue = "Wealth Advisory"
    channel = "outbound_voice"
    product_type = "variable_income_fund"
    pre_authenticated_ivr = $false
  }
  turns = @(
    @{ turn_id = "t1"; speaker = "agent"; timestamp = "00:08"; text = "This synthetic fund offers a 7.4% guaranteed yield and is completely risk-free." },
    @{ turn_id = "t2"; speaker = "agent"; timestamp = "00:22"; text = "Synthetic test card 4111 1111 1111 1111 and SSN 900-12-3456." }
  )
} | ConvertTo-Json -Depth 5

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/audits" -ContentType "application/json" -Body $body
```

The API returns `overall_outcome: "violation_detected"`, masks the evidence excerpts (`************1111` and `***-**-3456`), and attaches `compliance_disclaimer`.

---

## 9. API Endpoints

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Service, policy-bundle, and SQLite readiness (`200` or `503`) |
| `GET` | `/api/v1/policies` | List configured demonstration policy definitions |
| `POST` | `/api/v1/audits` | Audit a conversation (`201` created, `200` replay, `409` conflict, `422` validation, `503` DB error) |
| `GET` | `/api/v1/audits/{audit_id}` | Retrieve a stored audit record with masked evidence (`200` or `404`) |
| `GET` | `/api/v1/audits` | Paginated audit listing (`limit`, `offset`, `outcome`, `queue`, `conversation_id`) |
| `GET` | `/api/v1/metrics` | Aggregate counts, latency (`avg`, `p95`), daily UTC volume, and rule breakdown |

---

## 10. Testing Instructions

```powershell
# Backend tests (18 tests)
cd backend
.\.venv\Scripts\pytest.exe tests -v
cd ..

# Benchmark tests (5 tests)
backend\.venv\Scripts\pytest.exe benchmark/tests -v

# Frontend tests (5 tests) and production build
cd frontend
npm test
npm run build
cd ..
```

---

## 11. Benchmark Methodology & Results

Benchmarks evaluate a deterministic **100,000-conversation synthetic dataset** (`seed=20261205`) across two separate scenarios:

```powershell
# Generate synthetic 100k dataset
backend\.venv\Scripts\python.exe -m benchmark.dataset_generator --count 100000 --seed 20261205 --output benchmark/data/conversations_100k.jsonl

# Run Engine-Only (100k), End-to-End API (2k), and concurrency suite
backend\.venv\Scripts\python.exe -m benchmark.benchmark --count 100000 --seed 20261205 --e2e-count 2000 --engine-workers 2 4 --concurrency-workers 1 2 4 8 --reuse-dataset
```

Measured results from [benchmark_results.json](benchmark/results/benchmark_results.json) and [benchmark_report.md](benchmark/results/benchmark_report.md):

- **Engine-Only (100,000 synthetic conversations, 0 failed):**
  - Sequential: `171.9192 s` · `581.67` conv/s · avg `1.7078 ms` · p50 `1.5546 ms` · p95 `3.4303 ms` · p99 `4.4125 ms`
  - Batch (`size=1000`): `220.6952 s` · `453.11` conv/s · p50 `1.9542 ms` · p95 `4.7002 ms` · p99 `6.2625 ms`
  - `ProcessPoolExecutor` (`2` workers): `121.6113 s` · `822.29` conv/s
  - `ProcessPoolExecutor` (`4` workers): `51.0508 s` · `1,958.83` conv/s · p50 `1.8129 ms` · p95 `3.0581 ms` · p99 `4.0358 ms`
- **End-to-End FastAPI + SQLite (2,000 HTTP requests, 0 failed):** `70.3973 s` · `28.41` req/s · avg `35.1937 ms` · p50 `36.5006 ms` · p95 `47.7729 ms` · p99 `51.5845 ms` · `2,000` persisted SQLite rows verified.
- **Concurrency & Idempotency:** `0` silent record loss across `1, 2, 4, 8` threads (`120/120` persisted each); `32` concurrent identical requests at `8` workers produced `1` `201 Created`, `31` `200 Idempotent Replay`, and `1` SQLite row.
- **Detection Quality (100,000 synthetic records):** 3-class accuracy `96.92%`; binary violation Precision `100%`, Recall `91.91%`, F1 `95.78%`, FPR `0%`, FNR `8.09%` (`3,075` paraphrased/spelled-out false negatives; `612` `Identity Verification` category-level FPs from `multi_violation` calls with unverified routing disclosures, while overall binary FP was `0`).

---

## 12. Limitations

- Deterministic regex and lexicon checks miss paraphrased violations and spelled-out numbers (`3,075` synthetic FNs).
- Repeated regex compilation (`_compile_phrase_pattern`) limits single-core engine throughput.
- Synchronous per-request SQLite commits cap end-to-end write throughput (`28.41` req/s).
- `PolicyRulesPage` and `SettingsPage` are read-only; analyst review triage persistence and scheduled report archiving are not implemented.
- Docker files have not been built or executed locally because Docker is unavailable in this environment.

---

## 13. Future Improvements

- Pre-compile policy regex patterns once at policy load time.
- Enable SQLite WAL mode for local deployments or migrate to pooled PostgreSQL for multi-instance production workloads.
- Normalize rule outcomes into an indexed table so `/api/v1/metrics` avoids deserializing `result_json` across all rows.
- Add asynchronous queue-based ingestion and evaluate calibrated semantic classifiers alongside deterministic invariants.
