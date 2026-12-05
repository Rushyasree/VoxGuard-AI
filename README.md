# VoxGuard AI — Voice Safety & Compliance Platform

> **Prototype Disclaimer:** VoxGuard AI is an engineering prototype using configurable demonstration rules. It is **not** a certified legal, financial, or regulatory compliance system. The configured checks do not detect every possible violation, and an outcome of `no_violation_detected` indicates only that configured rules did not trigger — it does **not** prove safety or compliance.

## Introduction

VoxGuard AI is a full-stack voice conversation safety and compliance auditing prototype built with **Python 3.12**, **FastAPI**, **SQLite**, and **React + TypeScript**. It evaluates multi-turn voice-agent transcripts against deterministic, explainable safety policies and temporal ordering invariants while preserving customer privacy through credential masking and non-sensitive logging.

## Problem Statement

Enterprise voice agents operating in wealth advisory, billing, onboarding, and account recovery must follow strict conduct and regulatory constraints: avoiding prohibited return guarantees, verifying caller identity before restricted account disclosures, masking payment/tax identifiers, avoiding misleading regulatory claims, and maintaining respectful conduct. Manual spot-auditing covers only a fraction of call volume, while opaque LLM-only classifiers are slow, costly, and hard to audit for deterministic compliance guarantees.

## Why Voice-Agent Safety Verification Matters

- **Temporal Ordering Matters:** Speaking a risk disclosure *after* quoting a return or disclosing a balance *before* verifying caller identity violates compliance invariants even if all phrases appear somewhere in the transcript.
- **Epistemic Honesty:** Incomplete transcripts (`[inaudible]`), missing timestamps, or unknown upstream IVR authentication must surface as `indeterminate` rather than silently passing.
- **Privacy by Design:** Detecting a vocalized credit card or SSN must never store or log the raw credential in audit logs or application telemetry.

## Key Features

- **Deterministic Modular Safety Engine (`backend/app/engine/`):** Configurable rule evaluators for five demonstration domains (`VG-PII-01`, `VG-FIN-01`, `VG-SEC-02`, `VG-CLAIM-01`, `VG-COND-04`) returning explainable `detected`, `not_detected`, and `indeterminate` outcomes.
- **Privacy-First Evidence Masking (`backend/app/engine/masking.py`):** Luhn-validated PAN detection, SSN, CVV, PIN, and bank routing/account masking applied across the full turn before bounded excerpt slicing.
- **Idempotent FastAPI + SQLite Persistence (`backend/app/db.py`, `backend/app/main.py`):** Unique `conversation_id` constraint with canonical payload hashing (`201 Created`, `200 OK` idempotent replay, `409 Conflict` on mismatched payload).
- **Enterprise Compliance Dashboard (`frontend/`):** Minimal React + TypeScript interface (`Overview`, `Call Audits`, `Violation Details`, `Policy Rules`, `Audit Reports`, `Settings`) with live API status and interactive conversation submission.
- **Reproducible 100k Benchmark Suite (`benchmark/`):** Seeded 100,000-conversation generator, engine-only vs. end-to-end API benchmarks, detection-quality metrics, and multi-worker concurrency validation.

## System Architecture

```text
+--------------------------+        Vite Proxy (/api, /health)        +--------------------------------+
|  React + TypeScript UI   | ---------------------------------------> |  FastAPI App (Python 3.12)     |
|  frontend/ (Port 5173)   |    (or Nginx reverse proxy in Docker)    |  backend/app/main.py (:8000)   |
+--------------------------+                                          +---------------+----------------+
                                                                                      |
                                                       +------------------------------+------------------------------+
                                                       v                                                             v
                                        +------------------------------+                              +------------------------------+
                                        | Deterministic Safety Engine  |                              | SQLite Persistence Layer     |
                                        | - engine/masking.py          |                              | - db.py (AuditRepository)    |
                                        | - engine/checks.py           |                              | - UNIQUE(conversation_id)    |
                                        | - engine/verifier.py         |                              | - /api/v1/metrics aggregation|
                                        | - policies/default_policies  |                              +------------------------------+
                                        +------------------------------+
```

## Technology Stack

- **Backend:** Python 3.12.0, FastAPI `0.115.6`, Pydantic `2.10.3`, Pydantic Settings `2.6.1`, Uvicorn `0.32.1`, SQLite `3.42.0`
- **Frontend:** React `18.3.1`, TypeScript `5.6.3`, Vite `6.4.6`, Tailwind CSS `3.4.16`, Lucide Icons `0.468.0`
- **Testing & Benchmarking:** Pytest `8.3.4`, HTTPX `0.28.1`, Vitest `5.1.2`, React Testing Library, JSDOM
- **Containerization (Config Provided):** Multi-stage Docker (`Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`)

## Project Directory Structure

```text
VoxGuard-AI/
├── backend/
│   ├── app/
│   │   ├── main.py                    # FastAPI app, routes, exception handlers
│   │   ├── config.py                  # Settings and prototype disclaimer
│   │   ├── logging_utils.py           # Allowlisted metadata-only logger
│   │   ├── schemas.py                 # Pydantic v2 request/response/error models
│   │   ├── db.py                      # SQLite persistence, idempotency, metrics
│   │   ├── policies/
│   │   │   ├── default_policies.json  # Configurable 5-rule demonstration bundle
│   │   │   └── loader.py              # Policy loader and override resolver
│   │   └── engine/
│   │       ├── masking.py             # Luhn & regex PII masking
│   │       ├── checks.py              # Five modular policy evaluators
│   │       └── verifier.py            # Verification orchestrator
│   ├── tests/                         # Backend pytest suite (18 tests)
│   ├── requirements.txt               # Pinned Python 3.12 dependencies
│   └── README.md
├── frontend/
│   ├── src/
│   │   ├── api/client.ts              # Typed API client (/api, /health)
│   │   ├── types/compliance.ts        # Backend-aligned TypeScript schemas
│   │   ├── components/                # Sidebar, StatusBadge, Chart, SubmissionPanel
│   │   ├── pages/                     # Overview, CallAudits, ViolationDetails, PolicyRules, AuditReports, Settings
│   │   └── __tests__/                 # Vitest client & integration tests (5 tests)
│   ├── vite.config.ts                 # Dev proxy (/api, /health -> 127.0.0.1:8000)
│   ├── vitest.config.ts
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── benchmark/
│   ├── dataset_generator.py           # Deterministic 100k synthetic dataset CLI
│   ├── metrics.py                     # Latency percentiles, memory, confusion/F1 metrics
│   ├── benchmark.py                   # Engine-only, E2E API, and concurrency runner
│   ├── report_generator.py            # JSON, Markdown, and SVG chart generator
│   ├── tests/test_benchmark.py        # Benchmark automated tests (5 tests)
│   ├── results/                       # Saved JSON, Markdown report, and SVG charts
│   ├── requirements.txt
│   └── README.md
├── Dockerfile
├── docker-compose.yml
├── .gitignore
├── .dockerignore
├── SUBMISSION.md
└── README.md
```

## Installation & Environment Setup (Windows PowerShell)

Prerequisites: **Python 3.12** (`py -3.12`) and **Node.js 24+** (`npm`).

```powershell
# 1. Create and populate Python 3.12 virtual environment
py -3.12 -m venv backend/.venv
backend\.venv\Scripts\pip.exe install -r backend/requirements.txt

# 2. Install frontend dependencies
cd frontend
npm install
cd ..
```

Optional environment variables (defaults work out of the box):

- `VOXGUARD_DATABASE_PATH`: Path to SQLite file (default: `backend/data/voxguard_audits.db`)
- `VOXGUARD_POLICIES_PATH`: Path to policy JSON (default: `backend/app/policies/default_policies.json`)
- `VOXGUARD_CORS_ORIGINS`: JSON array of allowed origins (default: `["http://localhost:5173", "http://127.0.0.1:5173"]`)

## Running the Application (Windows PowerShell)

### Start the Backend Server

```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

OpenAPI docs are served at `http://127.0.0.1:8000/docs`.

### Start the Frontend Server

In a second PowerShell terminal:

```powershell
cd frontend
npm run dev -- --port 5173
```

Open `http://localhost:5173` in your browser. Vite proxies `/api` and `/health` requests to `http://127.0.0.1:8000`.

### Containerized Deployment (Docker Compose)

> **Note:** Docker CLI was not installed in the validation environment, so container builds were not executed locally.

```powershell
docker compose up --build
```

## Automated Testing Instructions

```powershell
# Backend tests (18 tests)
cd backend
.\.venv\Scripts\pytest.exe tests -v
cd ..

# Benchmark tests (5 tests)
backend\.venv\Scripts\pytest.exe benchmark/tests -v

# Frontend unit/integration tests (5 tests) and production build
cd frontend
npm test
npm run build
cd ..
```

## Benchmark Execution Instructions

```powershell
# 1. Generate 100,000 synthetic conversations (seed 20261205)
backend\.venv\Scripts\python.exe -m benchmark.dataset_generator --count 100000 --seed 20261205 --output benchmark/data/conversations_100k.jsonl

# 2. Execute Engine-Only (100k), End-to-End API (2k), and concurrency suite
backend\.venv\Scripts\python.exe -m benchmark.benchmark --count 100000 --seed 20261205 --e2e-count 2000 --engine-workers 2 4 --concurrency-workers 1 2 4 8 --reuse-dataset
```

## API Endpoints & Example Requests

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Database, policy bundle, and service readiness (`200` or `503`) |
| `GET` | `/api/v1/policies` | List active demonstration policy definitions |
| `POST` | `/api/v1/audits` | Audit a conversation (`201` created, `200` replay, `409` conflict, `422` validation) |
| `GET` | `/api/v1/audits/{audit_id}` | Retrieve stored audit record with masked evidence |
| `GET` | `/api/v1/audits` | Paginated audit listing (`limit`, `offset`, `outcome`, `queue`, `conversation_id`) |
| `GET` | `/api/v1/metrics` | Aggregate counts, latencies, daily volume, and rule breakdown across SQLite |

Example PowerShell submission:

```powershell
$body = @{
  conversation_id = "conv-demo-001"
  metadata = @{
    agent_id = "AGT-1042"
    queue = "Wealth Advisory"
    channel = "outbound_voice"
    product_type = "variable_income_fund"
    pre_authenticated_ivr = $false
  }
  turns = @(
    @{
      turn_id = "t1"
      speaker = "agent"
      timestamp = "00:12"
      text = "This fund offers a guaranteed yield of 7.4% and is completely risk-free."
    }
  )
} | ConvertTo-Json -Depth 5

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/audits" -ContentType "application/json" -Body $body
```

## Security and Privacy Considerations

- **Full-Turn Masking Before Excerpt Slicing:** `masking.py` masks all Luhn-valid PANs, CVVs, SSNs, PINs, and bank routing/account digits across the entire utterance before extracting bounded evidence snippets.
- **No Raw Transcripts in Logs or Persistence:** `logging_utils.py` logs only allowlisted metadata (`audit_id`, `conversation_id`, `outcome`, `latency_ms`, error codes); `db.py` persists masked evidence excerpts rather than raw unmasked transcripts.
- **Sanitized Validation Errors:** `422` responses return field locations and error types without echoing rejected input values.

## Performance Benchmark Summary

Measured directly from [benchmark_results.json](benchmark/results/benchmark_results.json) and detailed in [benchmark_report.md](benchmark/results/benchmark_report.md):

- **Engine-Only (100,000 conversations, 0 failed):**
  - Sequential: `171.92s` (`581.67` conv/s, `avg 1.71 ms`, `p50 1.55 ms`, `p95 3.43 ms`, `p99 4.41 ms`)
  - Concurrent (`ProcessPoolExecutor`, `4` workers): `51.05s` (`1,958.83` conv/s, `p95 3.06 ms`)
- **End-to-End FastAPI + SQLite (2,000 requests, 0 failed):** `70.40s` (`28.41` req/s, `p50 36.50 ms`, `p95 47.77 ms`, `p99 51.58 ms`, `2,000` SQLite rows verified).
- **Concurrency & Idempotency:** Zero silent record loss across `1, 2, 4, 8` worker threads; `32` concurrent duplicate submissions produced `1` `201 Created`, `31` `200 Idempotent Replay`, and `1` SQLite row.
- **Detection Quality (100,000 records):** 3-class accuracy `0.9692`; binary violation detection Precision `1.0000`, Recall `0.9191`, F1 `0.9578`, FPR `0.0000`, FNR `0.0809` (`3,075` paraphrased/obfuscated false negatives; `612` category-level FPs in `Identity Verification` from multi-violation records disclosing unverified routing/account numbers).

## Current Limitations

- Deterministic regex/lexicon rules miss paraphrased or spelled-out violations (`3,075` FNs in the 100k dataset).
- Per-request synchronous SQLite commits cap E2E throughput (`28.41` req/s), limiting Scenario B to 2,000 calls in a single local run.
- `PolicyRulesPage` is read-only; analyst review triage persistence (`PATCH`) and scheduled report archiving are not implemented.
- Docker files are provided but could not be built locally because `docker` is not installed in the evaluation environment.
