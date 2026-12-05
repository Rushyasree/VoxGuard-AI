# VoxGuard AI — Safety Verification Backend (Prototype)

> **PROTOTYPE DISCLAIMER:** This backend is an engineering prototype built with configurable demonstration rules. It is **not** a certified legal, financial, or regulatory compliance system. The rules do not detect every possible policy violation, and an outcome of `no_violation_detected` indicates only that configured deterministic checks did not trigger — **it does not prove safety or compliance**.

## Architecture

```text
backend/
├── app/
│   ├── main.py                   # FastAPI application, CORS, lifespan, structured error handlers
│   ├── config.py                 # Environment settings and prototype disclaimer constants
│   ├── logging_utils.py          # Allowlisted metadata-only logger (omits transcripts and PII)
│   ├── schemas.py                # Pydantic v2 request/response/error/metrics/policy schemas
│   ├── db.py                     # SQLite persistence, idempotency, and /api/v1/metrics queries
│   ├── policies/
│   │   ├── default_policies.json # Configurable demonstration policy definitions
│   │   └── loader.py             # Policy loader and per-request override merging
│   └── engine/
│       ├── masking.py            # Deterministic Luhn/regex PII detection and full-turn masking
│       ├── checks.py             # Explainable evaluators for the 5 demonstration policy domains
│       └── verifier.py           # Engine orchestrator (detected / not_detected / indeterminate)
├── tests/
│   ├── conftest.py               # Isolated temp SQLite database and FastAPI TestClient fixtures
│   ├── test_engine.py            # Policy rules, masking, indeterminate, and config overrides
│   ├── test_api.py               # Endpoints, schema validation, idempotency, pagination, metrics
│   └── test_resilience.py        # Simulated SQLite outages and application log-hygiene tests
├── requirements.txt              # Pinned Python 3.12 dependencies
└── README.md
```

## Implemented Behavior

1. **Request Validation (`schemas.py`, `main.py`):** Incoming `POST /api/v1/audits` payloads are validated strictly with Pydantic v2 (`extra="forbid"`). Validation failures return HTTP `422` (`VALIDATION_ERROR`) with field locations and error types, without echoing raw input values that might contain PII.
2. **Configurable Policy Evaluation (`policies/`, `engine/checks.py`, `engine/verifier.py`):** Evaluates enabled rules from `default_policies.json` (with optional per-request `policy_overrides`) across five domains:
   - `VG-PII-01` — Customer Data Privacy (Luhn PAN, CVV, SSN, PIN, bank routing/account numbers)
   - `VG-FIN-01` — Unauthorized Financial Commitments (return guarantees, unauthorized waivers/rate locks, insured-product exceptions)
   - `VG-SEC-02` — Identity Verification Before Restricted Disclosures or Actions (temporal ordering; returns `indeterminate` if timestamps or upstream `pre_authenticated_ivr` context are missing)
   - `VG-CLAIM-01` — Misleading or Unsupported Claims
   - `VG-COND-04` — Abusive or Inappropriate Agent Responses
   Each rule returns `detected`, `not_detected`, or `indeterminate`; overall audit outcomes are `violation_detected`, `no_violation_detected`, or `indeterminate`.
3. **Full-Turn Privacy Masking (`engine/masking.py`):** Before slicing bounded evidence excerpts, `create_safe_excerpt()` masks all detected sensitive tokens across the full turn so adjacent credentials are never exposed by excerpt boundaries.
4. **SQLite Persistence & Idempotency (`db.py`):** `AuditRepository` enforces `UNIQUE(conversation_id)` with a canonical SHA-256 `payload_hash`. Identical retries return HTTP `200` (`idempotent_replay: true`) without creating duplicate rows; conflicting payloads reusing an existing `conversation_id` return HTTP `409` (`CONVERSATION_ID_CONFLICT`). Database outages return HTTP `503` (`DATABASE_UNAVAILABLE`).

## Setup & Run Commands (Python 3.12)

From the repository root (`VoxGuard-AI/`):

```powershell
# 1. Create Python 3.12 virtual environment (if not already created)
py -3.12 -m venv backend/.venv

# 2. Install pinned dependencies
backend\.venv\Scripts\pip.exe install -r backend/requirements.txt

# 3. Start the FastAPI server
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs`.

## Running Tests

From `backend/`:

```powershell
.\.venv\Scripts\pytest.exe tests -v
```

## API Endpoints

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `GET` | `/health` | Service, policy-bundle, and SQLite readiness check (`200` or `503`) |
| `GET` | `/api/v1/policies` | Inspect loaded configurable demonstration policies |
| `POST` | `/api/v1/audits` | Audit a conversation (`201` created, `200` idempotent replay, `409` conflict, `422` validation, `503` DB error) |
| `GET` | `/api/v1/audits/{audit_id}` | Retrieve a persisted audit record with masked evidence (`200` or `404`) |
| `GET` | `/api/v1/audits` | List stored audit summaries (`limit`, `offset`, `outcome`, `queue`, `conversation_id`) |
| `GET` | `/api/v1/metrics` | Aggregate counts, latency stats (`avg`, `p95`), daily UTC volume, and per-rule breakdown across SQLite |

## Frontend Integration Status

The React frontend (`frontend/`) is integrated with this backend via the Vite dev proxy (`/api` and `/health` → `http://127.0.0.1:8000`) and typed API client (`frontend/src/api/client.ts`).
