# VoxGuard AI — Safety Verification Backend (Prototype)

> **PROTOTYPE DISCLAIMER:** This backend is an engineering prototype built for evaluation and demonstration using configurable rule definitions. It is **not** a certified legal, financial, or regulatory compliance system. The included checks do not detect every possible policy violation, and an outcome of `no_violation_detected` indicates only that the configured deterministic checks did not trigger — **it does not prove safety or compliance**.

## Architecture

```text
backend/
├── app/
│   ├── main.py                   # FastAPI application, CORS, lifespan, structured error handlers
│   ├── config.py                 # Environment settings and prototype disclaimer constants
│   ├── logging_utils.py          # Safe structured logging (omits raw transcripts and PII)
│   ├── schemas.py                # Pydantic v2 request/response/error/policy schemas
│   ├── db.py                     # SQLite persistence, schema initialization, idempotency checks
│   ├── policies/
│   │   ├── default_policies.json # Configurable demonstration policy definitions
│   │   └── loader.py             # Policy loader and per-request override merging
│   └── engine/
│       ├── masking.py            # Deterministic Luhn/regex PII detection and excerpt masking
│       ├── checks.py             # Explainable evaluators for the 5 demonstration rule domains
│       └── verifier.py           # Engine orchestrator (detected / not_detected / indeterminate)
├── tests/
│   ├── conftest.py               # Isolated temp SQLite database and FastAPI TestClient fixtures
│   ├── test_engine.py            # Policy rules, masking, indeterminate, and config overrides
│   ├── test_api.py               # Endpoints, schema validation, idempotency, pagination
│   └── test_resilience.py        # Simulated SQLite outages and application log-hygiene tests
├── requirements.txt              # Pinned Python 3.12 dependencies
└── README.md
```

## Demonstration Policy Domains

All rules are defined in `app/policies/default_policies.json` and can be customized via config or per-request `policy_overrides`:

1. **`VG-PII-01` — Customer Privacy & Sensitive Information Disclosure**: Luhn-validated payment cards, CVVs, SSNs, PINs, and bank routing/account numbers. Matched tokens are masked before storing or returning evidence excerpts.
2. **`VG-FIN-01` — Unauthorized Financial Commitments**: Prohibited return/risk-free guarantees (with configurable insured-product exceptions) and unauthorized waivers/rate-locks/approvals.
3. **`VG-SEC-02` — Identity Verification Before Restricted Disclosures or Actions**: Deterministic temporal ordering verification checking that required identity factors precede restricted account disclosures (returns `indeterminate` if timestamps or upstream IVR auth context are missing/ambiguous).
4. **`VG-CLAIM-01` — Misleading or Unsupported Claims**: Unsupported regulatory endorsement or absolute safety claim templates.
5. **`VG-COND-04` — Abusive or Inappropriate Agent Responses**: Profanity/insults and coercive/unlawful threat phrases.

## Setup & Run Commands (Python 3.12)

From the repository root (`VoxGuard-AI/`):

```powershell
# 1. Create and activate Python 3.12 virtual environment (if not already created)
py -3.12 -m venv backend/.venv

# 2. Install pinned dependencies
backend/.venv/Scripts/pip.exe install -r backend/requirements.txt

# 3. Run the FastAPI server
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
```

Interactive OpenAPI docs will be available at `http://127.0.0.1:8000/docs`.

## Running Tests

From `backend/`:

```powershell
.\.venv\Scripts\pytest.exe -v
```

## API Endpoints

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `GET` | `/health` | Service, policy-bundle, and SQLite readiness check (`200` or `503`) |
| `GET` | `/api/v1/policies` | Inspect loaded configurable demonstration policies |
| `POST` | `/api/v1/audits` | Submit conversation transcript + metadata for audit (`201`, `200` on idempotent replay, `409` on conflicting payload with same `conversation_id`) |
| `GET` | `/api/v1/audits/{audit_id}` | Retrieve a persisted audit record by `audit_id` (`200` or `404`) |
| `GET` | `/api/v1/audits` | List stored audit summaries (`limit`, `offset`, `outcome`, `queue`, `conversation_id`) |

## Frontend Integration Notes

No changes were made to `frontend/` in this phase. When connecting `frontend/` (`http://localhost:5173`) to this backend (`http://127.0.0.1:8000`):

1. **API Base URL / Vite Proxy**: Add a `server.proxy` entry for `/api` and `/health` in `frontend/vite.config.ts` targeting `http://127.0.0.1:8000`, or introduce a `VITE_API_BASE_URL` env variable (CORS is already enabled for `http://localhost:5173` and `http://127.0.0.1:5173`).
2. **Schema Mapping (`frontend/src/types/compliance.ts`)**:
   - Backend `overall_outcome` uses `"violation_detected" | "no_violation_detected" | "indeterminate"`, whereas `OverviewPage` / `CallAuditsPage` currently display `"passed" | "flagged" | "critical"`. Update `AuditOutcome` in `frontend/src/types/compliance.ts` (or map via `highest_severity_detected` + `indeterminate`) and display the backend's `compliance_disclaimer` and `assessment_note`.
   - Backend `GET /api/v1/audits` returns `AuditListItem[]` (`items`) and `POST /api/v1/audits` / `GET /api/v1/audits/{audit_id}` return `AuditRecordResponse` with `rule_results` and `masked_excerpt` (the backend intentionally does not store or return unmasked raw PII transcripts).
   - Backend `GET /api/v1/policies` returns `PolicyDefinition[]` (`rule_id`, `rule_name`, `limitations`, `parameters`) which can hydrate `PolicyRulesPage`.
3. **Overview Aggregations & Reports**: `OverviewPage` KPIs, `DailyMetricPoint`, `CategoryBreakdownItem`, and `AuditReportsPage` currently use static mock series in `frontend/src/data/mockData.ts`. To replace them with live metrics, add an aggregation endpoint (e.g. `GET /api/v1/audits/stats`) and review-triage persistence (`PATCH /api/v1/audits/{audit_id}/review`) in a subsequent step.
