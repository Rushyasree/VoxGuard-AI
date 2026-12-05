"""Automated tests for dataset generation, metrics, reports, and benchmark concurrency."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_ROOT = REPO_ROOT / "backend"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import DEFAULT_POLICIES_PATH  # noqa: E402
from app.policies.loader import load_policy_bundle  # noqa: E402
from app.schemas import AuditSubmitRequest  # noqa: E402
from benchmark.benchmark import execute_full_benchmark, run_engine_only_benchmark  # noqa: E402
from benchmark.dataset_generator import generate_dataset, write_dataset_jsonl  # noqa: E402
from benchmark.metrics import (  # noqa: E402
    POLICY_CATEGORIES,
    PredictionObservation,
    compute_binary_metrics,
    compute_performance_stats,
    evaluate_detection_quality,
)


def test_dataset_generation_is_reproducible_and_valid() -> None:
    batch_a = list(generate_dataset(count=150, seed=42))
    batch_b = list(generate_dataset(count=150, seed=42))
    batch_c = list(generate_dataset(count=150, seed=99))

    assert batch_a == batch_b
    assert batch_a != batch_c
    assert len(batch_a) == 150

    # Every generated request must satisfy strict Pydantic AuditSubmitRequest schema
    for item in batch_a:
        AuditSubmitRequest.model_validate(item["request"])


def test_dataset_represents_all_five_categories_and_ground_truth_labels() -> None:
    records = list(generate_dataset(count=500, seed=12345))
    found_categories: set[str] = set()
    outcomes: set[str] = set()

    for rec in records:
        gt = rec["ground_truth"]
        outcomes.add(gt["expected_overall_outcome"])
        for cat in gt["expected_categories"]:
            found_categories.add(cat)
        if gt["expected_categories"]:
            assert gt["expected_overall_outcome"] == "violation_detected"

    assert set(POLICY_CATEGORIES).issubset(found_categories)
    assert {"no_violation_detected", "violation_detected", "indeterminate"}.issubset(outcomes)


def test_metric_calculations_exact_and_empty_dataset_safe() -> None:
    # Empty dataset checks
    empty_perf = compute_performance_stats([], 0.0, total_submitted=0, failed_count=0)
    assert empty_perf["processed_count"] == 0
    assert empty_perf["throughput_conv_per_sec"] == 0.0
    assert empty_perf["p95_latency_ms"] == 0.0

    empty_dq = evaluate_detection_quality([])
    assert empty_dq["total_evaluated"] == 0
    assert empty_dq["three_class_accuracy"] == 0.0
    assert empty_dq["overall_violation_detection"]["f1_score"] == 0.0

    # Hand-verified confusion counts: TP=2, FP=1, TN=1, FN=1
    bin_m = compute_binary_metrics(tp=2, fp=1, tn=1, fn=1)
    assert bin_m["accuracy"] == 0.6
    assert bin_m["precision"] == 0.6667
    assert bin_m["recall"] == 0.6667
    assert bin_m["false_positive_rate"] == 0.5
    assert bin_m["false_negative_rate"] == 0.3333

    observations = [
        PredictionObservation(
            expected_outcome="violation_detected",
            expected_categories=("Customer Privacy",),
            predicted_outcome="violation_detected",
            detected_categories=("Customer Privacy",),
            indeterminate_categories=(),
        ),
        PredictionObservation(
            expected_outcome="no_violation_detected",
            expected_categories=(),
            predicted_outcome="no_violation_detected",
            detected_categories=(),
            indeterminate_categories=(),
        ),
        PredictionObservation(
            expected_outcome="indeterminate",
            expected_categories=(),
            predicted_outcome="indeterminate",
            detected_categories=(),
            indeterminate_categories=("Identity Verification",),
        ),
    ]
    dq = evaluate_detection_quality(observations)
    assert dq["three_class_accuracy"] == 1.0
    assert dq["category_metrics"]["Customer Privacy"]["f1_score"] == 1.0


def test_invalid_records_are_counted_as_failed_not_silently_dropped() -> None:
    valid = list(generate_dataset(count=4, seed=7))
    invalid = {
        "request": {
            "conversation_id": "invalid-rec",
            "metadata": {"agent_id": "AGT-1"},
            "turns": [],  # Invalid: min_length=1
        },
        "ground_truth": {
            "expected_overall_outcome": "no_violation_detected",
            "expected_categories": [],
            "scenario_type": "invalid",
            "difficulty": "edge_case",
        },
    }
    engine_summary, dq = run_engine_only_benchmark(
        [*valid, invalid],
        batch_size=2,
        worker_counts=[1],
    )
    assert engine_summary["sequential"]["total_submitted"] == 5
    assert engine_summary["sequential"]["processed_count"] == 4
    assert engine_summary["sequential"]["failed_count"] == 1
    assert dq["total_evaluated"] == 4


def test_end_to_end_benchmark_and_report_generation(tmp_path: Path) -> None:
    dataset_path = tmp_path / "mini_100.jsonl"
    results_dir = tmp_path / "results"

    # Verify empty generator edge case as well
    empty_meta = write_dataset_jsonl(tmp_path / "empty.jsonl", count=0, seed=1)
    assert empty_meta["count"] == 0

    results = execute_full_benchmark(
        dataset_path=dataset_path,
        count=60,
        seed=2026,
        e2e_count=20,
        batch_size=20,
        engine_workers=[2],
        concurrency_workers=[1, 4],
        results_dir=results_dir,
        regenerate_dataset=True,
    )

    assert results["engine_only"]["sequential"]["processed_count"] == 60
    assert results["end_to_end_api"]["sequential"]["processed_count"] == 20
    assert results["end_to_end_api"]["persisted_rows_verified"] == 20

    # Concurrent duplicate stress test must create exactly 1 row and replay the rest cleanly
    dup = results["concurrency_and_integrity"]["duplicate_idempotency_stress"]
    assert dup["persisted_rows"] == 1
    assert dup["created_201"] == 1
    assert dup["replayed_200"] == 31
    assert dup["other_errors"] == 0

    for w_run in results["concurrency_and_integrity"]["worker_runs"]:
        assert w_run["silent_loss"] == 0
        assert w_run["other_errors"] == 0

    json_path = results_dir / "benchmark_results.json"
    md_path = results_dir / "benchmark_report.md"
    assert json_path.exists()
    assert md_path.exists()
    assert (results_dir / "latency_comparison.svg").exists()
    assert (results_dir / "category_metrics.svg").exists()

    parsed = json.loads(json_path.read_text(encoding="utf-8"))
    assert parsed["dataset"]["count"] == 60
    report_text = md_path.read_text(encoding="utf-8")
    assert "## 1. Executive Summary" in report_text
    assert "## 7. Detection-Quality Metrics" in report_text
    assert "## 11. Recommendations for Production Deployment" in report_text
    # Ensure existing backend policies remain untouched
    _, policies = load_policy_bundle(DEFAULT_POLICIES_PATH)
    assert len(policies) == 5
