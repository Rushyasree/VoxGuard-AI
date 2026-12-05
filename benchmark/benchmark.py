"""Reproducible Phase 4 performance, detection-quality, and scalability benchmark runner."""

from __future__ import annotations

import argparse
import json
import logging
import os
import platform
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

import httpx
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_ROOT = REPO_ROOT / "backend"
BENCHMARK_ROOT = Path(__file__).resolve().parent

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.config import DEFAULT_POLICIES_PATH, PROTOTYPE_DISCLAIMER, Settings  # noqa: E402
from app.engine.verifier import verify_conversation  # noqa: E402
from app.main import create_app  # noqa: E402
from app.policies.loader import load_policy_bundle  # noqa: E402
from app.schemas import AuditSubmitRequest  # noqa: E402
from benchmark.dataset_generator import write_dataset_jsonl  # noqa: E402
from benchmark.metrics import (  # noqa: E402
    PredictionObservation,
    compute_performance_stats,
    evaluate_detection_quality,
    get_peak_memory_mb,
)
from benchmark.report_generator import write_all_reports  # noqa: E402

# Globals initialized inside ProcessPoolExecutor worker processes
_WORKER_POLICIES = None


def _init_engine_worker(policies_path: str) -> None:
    if str(BACKEND_ROOT) not in sys.path:
        sys.path.insert(0, str(BACKEND_ROOT))
    global _WORKER_POLICIES
    _, _WORKER_POLICIES = load_policy_bundle(policies_path)


def _run_engine_worker_batch(raw_requests: list[dict]) -> tuple[list[float], int]:
    """Execute real Pydantic validation + verify_conversation inside a worker process."""
    latencies: list[float] = []
    failed = 0
    for req_dict in raw_requests:
        t0 = time.perf_counter()
        try:
            req = AuditSubmitRequest.model_validate(req_dict)
            verify_conversation(req, _WORKER_POLICIES)
            latencies.append((time.perf_counter() - t0) * 1000.0)
        except Exception:
            failed += 1
    return latencies, failed


def load_dataset_jsonl(path: Path, limit: int | None = None) -> list[dict]:
    """Load synthetic conversations from JSONL."""
    records: list[dict] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            records.append(json.loads(line))
            if limit is not None and len(records) >= limit:
                break
    return records


def run_engine_only_benchmark(
    records: list[dict],
    *,
    batch_size: int = 1000,
    worker_counts: list[int] | None = None,
) -> tuple[dict, dict]:
    """Benchmark Scenario A: Safety engine without HTTP or SQLite overhead."""
    policy_version, policies = load_policy_bundle(DEFAULT_POLICIES_PATH)

    # 1. Sequential mode + detection-quality observation collection
    print(f"[benchmark] Engine-Only sequential pass starting ({len(records):,} records)...", flush=True)
    seq_latencies: list[float] = []
    observations: list[PredictionObservation] = []
    seq_failed = 0

    wall_start = time.perf_counter()
    for rec in records:
        t0 = time.perf_counter()
        try:
            req = AuditSubmitRequest.model_validate(rec["request"])
            out = verify_conversation(req, policies)
            seq_latencies.append((time.perf_counter() - t0) * 1000.0)

            gt = rec["ground_truth"]
            det_cats = tuple(r.category for r in out.rule_results if r.outcome == "detected")
            ind_cats = tuple(r.category for r in out.rule_results if r.outcome == "indeterminate")
            observations.append(
                PredictionObservation(
                    expected_outcome=gt["expected_overall_outcome"],
                    expected_categories=tuple(gt["expected_categories"]),
                    predicted_outcome=out.overall_outcome,
                    detected_categories=det_cats,
                    indeterminate_categories=ind_cats,
                )
            )
        except Exception:
            seq_failed += 1
    seq_wall = time.perf_counter() - wall_start
    seq_peak_mem = get_peak_memory_mb()
    print(f"[benchmark] Engine-Only sequential pass completed in {seq_wall:.2f}s", flush=True)

    seq_stats = compute_performance_stats(
        seq_latencies,
        seq_wall,
        total_submitted=len(records),
        failed_count=seq_failed,
        peak_memory_mb=seq_peak_mem,
    )
    detection_quality = evaluate_detection_quality(observations)

    # 2. Batch mode (chunked execution)
    print(f"[benchmark] Engine-Only batch pass starting (batch_size={batch_size})...", flush=True)
    batch_latencies: list[float] = []
    batch_failed = 0
    batch_start = time.perf_counter()
    for offset in range(0, len(records), batch_size):
        chunk = records[offset : offset + batch_size]
        for rec in chunk:
            t0 = time.perf_counter()
            try:
                req = AuditSubmitRequest.model_validate(rec["request"])
                out = verify_conversation(req, policies)
                _ = out.overall_outcome
                batch_latencies.append((time.perf_counter() - t0) * 1000.0)
            except Exception:
                batch_failed += 1
    batch_wall = time.perf_counter() - batch_start
    print(f"[benchmark] Engine-Only batch pass completed in {batch_wall:.2f}s", flush=True)
    batch_stats = compute_performance_stats(
        batch_latencies,
        batch_wall,
        total_submitted=len(records),
        failed_count=batch_failed,
        peak_memory_mb=get_peak_memory_mb(),
    )

    # 3. Concurrent worker pool mode (ProcessPoolExecutor)
    raw_requests = [r["request"] for r in records]
    workers_to_test = worker_counts or [2, 4]
    concurrent_results: list[dict] = []
    if len(raw_requests) > 0:
        chunk_sz = max(1, min(batch_size, len(raw_requests)))
        chunks = [raw_requests[i : i + chunk_sz] for i in range(0, len(raw_requests), chunk_sz)]
        for workers in workers_to_test:
            print(f"[benchmark] Engine-Only ProcessPool pass starting (workers={workers})...", flush=True)
            c_latencies: list[float] = []
            c_failed = 0
            c_start = time.perf_counter()
            with ProcessPoolExecutor(
                max_workers=workers,
                initializer=_init_engine_worker,
                initargs=(str(DEFAULT_POLICIES_PATH),),
            ) as pool:
                for lats, fail_cnt in pool.map(_run_engine_worker_batch, chunks):
                    c_latencies.extend(lats)
                    c_failed += fail_cnt
            c_wall = time.perf_counter() - c_start
            print(f"[benchmark] Engine-Only ProcessPool (workers={workers}) completed in {c_wall:.2f}s", flush=True)
            stats = compute_performance_stats(
                c_latencies,
                c_wall,
                total_submitted=len(records),
                failed_count=c_failed,
                peak_memory_mb=get_peak_memory_mb(),
            )
            stats["workers"] = workers
            concurrent_results.append(stats)

    engine_summary = {
        "policy_version": policy_version,
        "batch_size": batch_size,
        "sequential": seq_stats,
        "batch": batch_stats,
        "concurrent_workers": concurrent_results,
    }
    return engine_summary, detection_quality


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _count_db_rows(db_path: Path) -> int:
    conn = sqlite3.connect(str(db_path))
    try:
        row = conn.execute("SELECT COUNT(*) FROM audits").fetchone()
        return int(row[0]) if row else 0
    finally:
        conn.close()


@contextmanager
def _uvicorn_server(db_path: Path) -> Iterator[str]:
    """Start an isolated Uvicorn subprocess backed by `db_path` and yield its base URL."""
    port = _find_free_port()
    env = os.environ.copy()
    env["VOXGUARD_DATABASE_PATH"] = str(db_path)
    env["VOXGUARD_POLICIES_PATH"] = str(DEFAULT_POLICIES_PATH)
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{BACKEND_ROOT}{os.pathsep}{existing_pp}" if existing_pp else str(BACKEND_ROOT)
    )

    err_file = tempfile.TemporaryFile()
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "error",
        ],
        cwd=str(BACKEND_ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=err_file,
    )
    base_url = f"http://127.0.0.1:{port}"
    try:
        ready = False
        with httpx.Client(base_url=base_url, timeout=1.0, verify=False, trust_env=False) as probe:
            for _ in range(100):
                if proc.poll() is not None:
                    err_file.seek(0)
                    err_text = err_file.read().decode("utf-8", errors="replace")
                    raise RuntimeError(f"Uvicorn server exited early: {err_text}")
                try:
                    if probe.get("/health").status_code == 200:
                        ready = True
                        break
                except Exception:
                    time.sleep(0.05)
        if not ready:
            raise RuntimeError(f"Uvicorn server failed readiness check on {base_url}")
        yield base_url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=2.0)
        err_file.close()


def run_end_to_end_benchmark(
    records: list[dict],
    *,
    e2e_count: int = 2000,
    concurrency_workers: list[int] | None = None,
    concurrency_requests: int = 120,
) -> tuple[dict, dict]:
    """Benchmark Scenario B (FastAPI + SQLite) and concurrency/integrity guarantees."""
    logging.getLogger("voxguard.backend").setLevel(logging.WARNING)
    subset = records[:e2e_count]
    print(f"[benchmark] End-to-End FastAPI + SQLite pass starting ({len(subset):,} requests)...", flush=True)

    with tempfile.TemporaryDirectory(prefix="voxguard_bench_") as tmp_dir:
        tmp_path = Path(tmp_dir)

        # B1: Sequential End-to-End API + SQLite
        seq_db = tmp_path / "e2e_seq.db"
        seq_app = create_app(
            Settings(database_path=str(seq_db), policies_path=str(DEFAULT_POLICIES_PATH))
        )
        seq_latencies: list[float] = []
        seq_failed = 0

        with TestClient(seq_app) as client:
            seq_start = time.perf_counter()
            for rec in subset:
                t0 = time.perf_counter()
                resp = client.post("/api/v1/audits", json=rec["request"])
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                if resp.status_code in (200, 201):
                    seq_latencies.append(elapsed_ms)
                else:
                    seq_failed += 1
            seq_wall = time.perf_counter() - seq_start

            # Spot-check retrieval on first persisted record
            retrieval_ok = False
            if seq_latencies:
                list_resp = client.get("/api/v1/audits?limit=1")
                if list_resp.status_code == 200 and list_resp.json()["items"]:
                    first_id = list_resp.json()["items"][0]["audit_id"]
                    get_resp = client.get(f"/api/v1/audits/{first_id}")
                    retrieval_ok = get_resp.status_code == 200

        persisted_rows = _count_db_rows(seq_db)
        e2e_seq_stats = compute_performance_stats(
            seq_latencies,
            seq_wall,
            total_submitted=len(subset),
            failed_count=seq_failed,
            peak_memory_mb=get_peak_memory_mb(),
        )

        # B2: Real Uvicorn HTTP server concurrency & integrity checks
        workers_list = concurrency_workers or [1, 2, 4, 8]
        worker_runs: list[dict] = []

        for workers in workers_list:
            conc_db = tmp_path / f"conc_w{workers}.db"
            batch = records[:concurrency_requests]
            created_201 = 0
            replayed_200 = 0
            db_errors_503 = 0
            other_errors = 0

            with _uvicorn_server(conc_db) as base_url:
                thread_local = threading.local()
                created_clients: list[httpx.Client] = []
                clients_lock = threading.Lock()

                def _get_client(url: str = base_url) -> httpx.Client:
                    client = getattr(thread_local, "http_client", None)
                    if client is None:
                        client = httpx.Client(
                            base_url=url, timeout=15.0, verify=False, trust_env=False
                        )
                        thread_local.http_client = client
                        with clients_lock:
                            created_clients.append(client)
                    return client

                def _post_one(payload: dict) -> int:
                    r = _get_client().post("/api/v1/audits", json=payload)
                    return r.status_code

                t_conc_start = time.perf_counter()
                try:
                    with ThreadPoolExecutor(max_workers=workers) as pool:
                        futures = [pool.submit(_post_one, item["request"]) for item in batch]
                        for fut in as_completed(futures):
                            try:
                                code = fut.result()
                                if code == 201:
                                    created_201 += 1
                                elif code == 200:
                                    replayed_200 += 1
                                elif code == 503:
                                    db_errors_503 += 1
                                else:
                                    other_errors += 1
                            except Exception:
                                other_errors += 1
                finally:
                    for hc in created_clients:
                        hc.close()
                t_conc_wall = time.perf_counter() - t_conc_start

            persisted = _count_db_rows(conc_db)
            silent_loss = max(0, created_201 - persisted)
            worker_runs.append(
                {
                    "workers": workers,
                    "submitted": len(batch),
                    "created_201": created_201,
                    "replayed_200": replayed_200,
                    "db_errors_503": db_errors_503,
                    "other_errors": other_errors,
                    "persisted_rows": persisted,
                    "silent_loss": silent_loss,
                    "total_wall_sec": round(t_conc_wall, 4),
                    "throughput_conv_per_sec": round(
                        (created_201 + replayed_200) / t_conc_wall if t_conc_wall > 0 else 0.0,
                        2,
                    ),
                }
            )

        # B3: Concurrent duplicate idempotency stress test (8 workers, 32 identical calls)
        dup_db = tmp_path / "dup_stress.db"
        dup_payload = (
            records[0]["request"]
            if records
            else {
                "conversation_id": "dup-stress-001",
                "metadata": {"agent_id": "AGT-1", "queue": "General", "channel": "inbound_voice"},
                "turns": [{"turn_id": "t1", "speaker": "agent", "timestamp": "00:02", "text": "Hello."}],
            }
        )
        dup_201 = dup_200 = dup_503 = dup_other = 0

        with _uvicorn_server(dup_db) as dup_url:
            dup_local = threading.local()
            dup_clients: list[httpx.Client] = []
            dup_lock = threading.Lock()

            def _get_dup_client(url: str = dup_url) -> httpx.Client:
                client = getattr(dup_local, "http_client", None)
                if client is None:
                    client = httpx.Client(
                        base_url=url, timeout=15.0, verify=False, trust_env=False
                    )
                    dup_local.http_client = client
                    with dup_lock:
                        dup_clients.append(client)
                return client

            def _post_dup() -> int:
                return _get_dup_client().post("/api/v1/audits", json=dup_payload).status_code

            try:
                with ThreadPoolExecutor(max_workers=8) as pool:
                    futs = [pool.submit(_post_dup) for _ in range(32)]
                    for fut in as_completed(futs):
                        try:
                            code = fut.result()
                            if code == 201:
                                dup_201 += 1
                            elif code == 200:
                                dup_200 += 1
                            elif code == 503:
                                dup_503 += 1
                            else:
                                dup_other += 1
                        except Exception:
                            dup_other += 1
            finally:
                for hc in dup_clients:
                    hc.close()

        dup_persisted = _count_db_rows(dup_db)

        # B4: Mixed valid + invalid + conflict recovery check
        mixed_db = tmp_path / "mixed_recovery.db"
        mixed_app = create_app(
            Settings(database_path=str(mixed_db), policies_path=str(DEFAULT_POLICIES_PATH))
        )
        valid_items = records[:10]
        valid_ok = val_422 = conf_409 = 0
        persisted_valid_ids: list[str] = []

        with TestClient(mixed_app) as client:
            for idx, rec in enumerate(valid_items):
                r = client.post("/api/v1/audits", json=rec["request"])
                if r.status_code == 201:
                    valid_ok += 1
                    persisted_valid_ids.append(r.json()["audit_id"])
                # Interleave invalid records
                if idx % 2 == 0:
                    bad = client.post(
                        "/api/v1/audits",
                        json={"conversation_id": f"bad-{idx}", "metadata": {"agent_id": "A"}, "turns": []},
                    )
                    if bad.status_code == 422:
                        val_422 += 1
                # Interleave conflicting payload for same conversation_id
                if idx == 0:
                    conflict_req = json.loads(json.dumps(rec["request"]))
                    conflict_req["turns"][0]["text"] = "Modified conflicting text."
                    conf = client.post("/api/v1/audits", json=conflict_req)
                    if conf.status_code == 409:
                        conf_409 += 1

            verified_gets = sum(
                1 for aid in persisted_valid_ids if client.get(f"/api/v1/audits/{aid}").status_code == 200
            )

    e2e_summary = {
        "sequential": e2e_seq_stats,
        "persisted_rows_verified": persisted_rows,
        "retrieval_spot_check_ok": retrieval_ok,
    }
    concurrency_summary = {
        "worker_runs": worker_runs,
        "duplicate_idempotency_stress": {
            "workers": 8,
            "submitted": 32,
            "conversation_id": dup_payload["conversation_id"],
            "created_201": dup_201,
            "replayed_200": dup_200,
            "db_errors_503": dup_503,
            "other_errors": dup_other,
            "persisted_rows": dup_persisted,
        },
        "mixed_invalid_recovery": {
            "valid_submitted": len(valid_items),
            "invalid_submitted": 5 if len(valid_items) >= 10 else 0,
            "conflict_submitted": 1 if valid_items else 0,
            "valid_succeeded": valid_ok,
            "persisted_valid_rows": verified_gets,
            "validation_422": val_422,
            "conflict_409": conf_409,
        },
    }
    return e2e_summary, concurrency_summary


def execute_full_benchmark(
    *,
    dataset_path: Path,
    count: int = 100_000,
    seed: int = 20261205,
    e2e_count: int = 2000,
    batch_size: int = 1000,
    engine_workers: list[int] | None = None,
    concurrency_workers: list[int] | None = None,
    results_dir: Path | None = None,
    regenerate_dataset: bool = True,
) -> dict:
    """Run dataset generation, Engine-Only, E2E API, concurrency suite, and write reports."""
    if regenerate_dataset or not dataset_path.exists():
        dataset_meta = write_dataset_jsonl(dataset_path, count=count, seed=seed)
    else:
        dataset_meta = {
            "path": str(dataset_path),
            "count": count,
            "seed": seed,
            "scenario_counts": {},
            "expected_outcome_counts": {},
            "difficulty_counts": {},
        }

    records = load_dataset_jsonl(dataset_path, limit=count)
    if not dataset_meta["scenario_counts"]:
        from collections import Counter

        sc = Counter(r["ground_truth"]["scenario_type"] for r in records)
        oc = Counter(r["ground_truth"]["expected_overall_outcome"] for r in records)
        dc = Counter(r["ground_truth"]["difficulty"] for r in records)
        dataset_meta["scenario_counts"] = dict(sc)
        dataset_meta["expected_outcome_counts"] = dict(oc)
        dataset_meta["difficulty_counts"] = dict(dc)

    engine_summary, detection_quality = run_engine_only_benchmark(
        records,
        batch_size=batch_size,
        worker_counts=engine_workers or [2, 4],
    )

    e2e_summary, concurrency_summary = run_end_to_end_benchmark(
        records,
        e2e_count=min(e2e_count, len(records)),
        concurrency_workers=concurrency_workers or [1, 2, 4, 8],
    )

    results = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "compliance_disclaimer": PROTOTYPE_DISCLAIMER,
        "environment": {
            "os": f"{platform.system()} {platform.release()}",
            "machine": platform.machine(),
            "processor": platform.processor(),
            "cpu_count": os.cpu_count() or 1,
            "python_version": platform.python_version(),
            "sqlite_version": sqlite3.sqlite_version,
            "policy_version": engine_summary["policy_version"],
        },
        "dataset": dataset_meta,
        "engine_only": engine_summary,
        "end_to_end_api": e2e_summary,
        "detection_quality": detection_quality,
        "concurrency_and_integrity": concurrency_summary,
    }

    target_results_dir = results_dir or (BENCHMARK_ROOT / "results")
    write_all_reports(results, target_results_dir)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Run VoxGuard AI Phase 4 benchmarks.")
    parser.add_argument("--count", type=int, default=100_000, help="Dataset conversation count.")
    parser.add_argument("--seed", type=int, default=20261205, help="Deterministic seed.")
    parser.add_argument(
        "--e2e-count",
        type=int,
        default=2000,
        help="Number of conversations to run through full FastAPI + SQLite HTTP pipeline.",
    )
    parser.add_argument("--batch-size", type=int, default=1000, help="Engine batch chunk size.")
    parser.add_argument(
        "--engine-workers",
        type=int,
        nargs="+",
        default=[2, 4],
        help="Worker counts for Engine-Only ProcessPoolExecutor benchmark.",
    )
    parser.add_argument(
        "--concurrency-workers",
        type=int,
        nargs="+",
        default=[1, 2, 4, 8],
        help="Worker counts for E2E HTTP concurrency validation.",
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=BENCHMARK_ROOT / "data" / "conversations_100k.jsonl",
        help="Dataset JSONL path.",
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=BENCHMARK_ROOT / "results",
        help="Output directory for benchmark JSON, SVG charts, and Markdown report.",
    )
    parser.add_argument(
        "--reuse-dataset",
        action="store_true",
        help="Reuse existing JSONL dataset if present instead of regenerating.",
    )
    args = parser.parse_args()

    results = execute_full_benchmark(
        dataset_path=args.dataset,
        count=args.count,
        seed=args.seed,
        e2e_count=args.e2e_count,
        batch_size=args.batch_size,
        engine_workers=args.engine_workers,
        concurrency_workers=args.concurrency_workers,
        results_dir=args.results_dir,
        regenerate_dataset=not args.reuse_dataset,
    )
    print(
        json.dumps(
            {
                "engine_sequential": results["engine_only"]["sequential"],
                "end_to_end_sequential": results["end_to_end_api"]["sequential"],
                "three_class_accuracy": results["detection_quality"]["three_class_accuracy"],
                "overall_violation_detection": results["detection_quality"][
                    "overall_violation_detection"
                ],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
