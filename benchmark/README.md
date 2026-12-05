# VoxGuard AI — Phase 4 Benchmarking & Scalability Validation

Reproducible performance, detection-quality, and concurrency benchmarking suite for the VoxGuard AI safety verification engine and FastAPI + SQLite pipeline.

## Directory Layout

- `dataset_generator.py` — Deterministic synthetic conversation generator (`100,000` calls by default) covering safe calls, all 5 policy violation categories, multi-violation calls, paraphrased/obfuscated edge cases, and indeterminate calls.
- `metrics.py` — Latency percentiles (`p50`, `p95`, `p99`), throughput, peak process memory, 3-class confusion matrix, binary violation detection metrics, and per-category Precision / Recall / F1 / FPR / FNR.
- `benchmark.py` — Executes Scenario A (Engine-Only sequential, batch, and `ProcessPoolExecutor` concurrent modes), Scenario B (End-to-End FastAPI + SQLite), and multi-threaded HTTP + SQLite concurrency/idempotency stress tests.
- `report_generator.py` — Writes `results/benchmark_results.json`, `results/benchmark_report.md`, and SVG charts generated strictly from measured output.
- `tests/test_benchmark.py` — Automated pytest suite covering dataset reproducibility, ground-truth labels, metric calculations, empty/invalid records, report generation, and concurrent duplicate idempotency.

## Setup (Python 3.12)

Uses the pinned Python 3.12 environment from `backend/.venv` (or install `benchmark/requirements.txt` into a Python 3.12 virtualenv):

```powershell
py -3.12 -m venv backend/.venv
backend/.venv/Scripts/pip.exe install -r benchmark/requirements.txt
```

## Exact Run Commands

From the repository root (`VoxGuard-AI/`):

```powershell
# 1. Generate the 100,000-conversation deterministic dataset
backend\.venv\Scripts\python.exe -m benchmark.dataset_generator --count 100000 --seed 20261205 --output benchmark/data/conversations_100k.jsonl

# 2. Run both Engine-Only (100,000 calls) and End-to-End API + SQLite benchmarks and generate reports
backend\.venv\Scripts\python.exe -m benchmark.benchmark --count 100000 --seed 20261205 --e2e-count 2000 --reuse-dataset

# 3. Run benchmark unit & integration tests
backend\.venv\Scripts\pytest.exe benchmark/tests -v
```
