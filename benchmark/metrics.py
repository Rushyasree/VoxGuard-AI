"""Latency, memory, throughput, and detection-quality metrics for VoxGuard benchmarks."""

from __future__ import annotations

import ctypes
import sys
import tracemalloc
from dataclasses import dataclass
from typing import Iterable, Sequence

POLICY_CATEGORIES: tuple[str, ...] = (
    "Customer Privacy",
    "Financial Commitments",
    "Identity Verification",
    "Misleading Claims",
    "Agent Conduct",
)

OUTCOME_LABELS: tuple[str, ...] = (
    "no_violation_detected",
    "violation_detected",
    "indeterminate",
)


def percentile(sorted_values: Sequence[float], q: float) -> float:
    """Compute linear-interpolated percentile (0 <= q <= 100) from sorted values."""
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    pos = (q / 100.0) * (len(sorted_values) - 1)
    lower = int(pos)
    upper = min(lower + 1, len(sorted_values) - 1)
    weight = pos - lower
    return float(sorted_values[lower] * (1.0 - weight) + sorted_values[upper] * weight)


def compute_performance_stats(
    latencies_ms: Sequence[float],
    total_wall_sec: float,
    *,
    total_submitted: int,
    failed_count: int = 0,
    peak_memory_mb: float | None = None,
) -> dict:
    """Summarize execution latency, throughput, and memory from observed timings."""
    processed = len(latencies_ms)
    if processed == 0:
        return {
            "total_submitted": total_submitted,
            "processed_count": 0,
            "failed_count": failed_count,
            "total_wall_sec": round(total_wall_sec, 4),
            "throughput_conv_per_sec": 0.0,
            "avg_latency_ms": 0.0,
            "min_latency_ms": 0.0,
            "p50_latency_ms": 0.0,
            "p95_latency_ms": 0.0,
            "p99_latency_ms": 0.0,
            "max_latency_ms": 0.0,
            "peak_memory_mb": round(peak_memory_mb, 2) if peak_memory_mb is not None else None,
        }

    ordered = sorted(latencies_ms)
    avg_ms = sum(ordered) / processed
    throughput = processed / total_wall_sec if total_wall_sec > 0 else 0.0
    return {
        "total_submitted": total_submitted,
        "processed_count": processed,
        "failed_count": failed_count,
        "total_wall_sec": round(total_wall_sec, 4),
        "throughput_conv_per_sec": round(throughput, 2),
        "avg_latency_ms": round(avg_ms, 4),
        "min_latency_ms": round(ordered[0], 4),
        "p50_latency_ms": round(percentile(ordered, 50.0), 4),
        "p95_latency_ms": round(percentile(ordered, 95.0), 4),
        "p99_latency_ms": round(percentile(ordered, 99.0), 4),
        "max_latency_ms": round(ordered[-1], 4),
        "peak_memory_mb": round(peak_memory_mb, 2) if peak_memory_mb is not None else None,
    }


def _safe_div(num: float, den: float) -> float:
    return num / den if den > 0 else 0.0


def compute_binary_metrics(tp: int, fp: int, tn: int, fn: int) -> dict:
    """Calculate Accuracy, Precision, Recall, F1, FPR, and FNR from confusion counts."""
    total = tp + fp + tn + fn
    accuracy = _safe_div(tp + tn, total)
    precision = _safe_div(tp, tp + fp)
    recall = _safe_div(tp, tp + fn)
    f1 = _safe_div(2 * precision * recall, precision + recall)
    fpr = _safe_div(fp, fp + tn)
    fnr = _safe_div(fn, fn + tp)
    return {
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "support_positive": tp + fn,
        "support_negative": tn + fp,
        "accuracy": round(accuracy, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1_score": round(f1, 4),
        "false_positive_rate": round(fpr, 4),
        "false_negative_rate": round(fnr, 4),
    }


@dataclass(frozen=True)
class PredictionObservation:
    """Single paired ground-truth vs. predicted outcome observation."""

    expected_outcome: str
    expected_categories: tuple[str, ...]
    predicted_outcome: str
    detected_categories: tuple[str, ...]
    indeterminate_categories: tuple[str, ...]


def evaluate_detection_quality(
    observations: Iterable[PredictionObservation],
) -> dict:
    """Evaluate 3-class accuracy, binary violation detection, and per-category quality."""
    obs_list = list(observations)
    total = len(obs_list)

    confusion: dict[str, dict[str, int]] = {
        actual: {pred: 0 for pred in OUTCOME_LABELS} for actual in OUTCOME_LABELS
    }
    predicted_counts = {label: 0 for label in OUTCOME_LABELS}
    expected_counts = {label: 0 for label in OUTCOME_LABELS}

    bin_tp = bin_fp = bin_tn = bin_fn = 0
    cat_counts: dict[str, dict[str, int]] = {
        cat: {"tp": 0, "fp": 0, "tn": 0, "fn": 0, "indeterminate": 0}
        for cat in POLICY_CATEGORIES
    }

    exact_matches = 0
    for obs in obs_list:
        if obs.expected_outcome in confusion and obs.predicted_outcome in confusion[obs.expected_outcome]:
            confusion[obs.expected_outcome][obs.predicted_outcome] += 1
        if obs.expected_outcome in expected_counts:
            expected_counts[obs.expected_outcome] += 1
        if obs.predicted_outcome in predicted_counts:
            predicted_counts[obs.predicted_outcome] += 1
        if obs.expected_outcome == obs.predicted_outcome:
            exact_matches += 1

        actual_pos = obs.expected_outcome == "violation_detected"
        pred_pos = obs.predicted_outcome == "violation_detected"
        if actual_pos and pred_pos:
            bin_tp += 1
        elif not actual_pos and pred_pos:
            bin_fp += 1
        elif not actual_pos and not pred_pos:
            bin_tn += 1
        else:
            bin_fn += 1

        exp_set = set(obs.expected_categories)
        det_set = set(obs.detected_categories)
        ind_set = set(obs.indeterminate_categories)
        for cat in POLICY_CATEGORIES:
            c_actual = cat in exp_set
            c_pred = cat in det_set
            if c_actual and c_pred:
                cat_counts[cat]["tp"] += 1
            elif not c_actual and c_pred:
                cat_counts[cat]["fp"] += 1
            elif not c_actual and not c_pred:
                cat_counts[cat]["tn"] += 1
            else:
                cat_counts[cat]["fn"] += 1
            if cat in ind_set:
                cat_counts[cat]["indeterminate"] += 1

    category_metrics = {}
    for cat in POLICY_CATEGORIES:
        c = cat_counts[cat]
        metrics = compute_binary_metrics(c["tp"], c["fp"], c["tn"], c["fn"])
        metrics["indeterminate_predictions"] = c["indeterminate"]
        category_metrics[cat] = metrics

    return {
        "total_evaluated": total,
        "three_class_accuracy": round(_safe_div(exact_matches, total), 4),
        "expected_outcome_counts": expected_counts,
        "predicted_outcome_counts": predicted_counts,
        "three_class_confusion_matrix": confusion,
        "overall_violation_detection": compute_binary_metrics(bin_tp, bin_fp, bin_tn, bin_fn),
        "category_metrics": category_metrics,
    }


class _ProcessMemoryCounters(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong),
        ("PageFaultCount", ctypes.c_ulong),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def get_peak_memory_mb() -> float:
    """Return process peak RSS / working set in MiB (or tracemalloc peak as fallback)."""
    if sys.platform == "win32":
        try:
            from ctypes import wintypes

            counters = _ProcessMemoryCounters()
            counters.cb = ctypes.sizeof(counters)
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.GetCurrentProcess.restype = wintypes.HANDLE
            k32_get_mem = getattr(kernel32, "K32GetProcessMemoryInfo", None)
            if k32_get_mem is None:
                psapi = ctypes.WinDLL("psapi", use_last_error=True)
                k32_get_mem = psapi.GetProcessMemoryInfo
            k32_get_mem.argtypes = [
                wintypes.HANDLE,
                ctypes.POINTER(_ProcessMemoryCounters),
                wintypes.DWORD,
            ]
            k32_get_mem.restype = wintypes.BOOL

            handle = kernel32.GetCurrentProcess()
            if k32_get_mem(handle, ctypes.byref(counters), counters.cb):
                return counters.PeakWorkingSetSize / (1024.0 * 1024.0)
        except Exception:
            pass
    else:
        try:
            import resource

            ru = resource.getrusage(resource.RUSAGE_SELF)
            return ru.ru_maxrss / 1024.0
        except Exception:
            pass

    if tracemalloc.is_tracing():
        _, peak = tracemalloc.get_traced_memory()
        return peak / (1024.0 * 1024.0)
    return 0.0
