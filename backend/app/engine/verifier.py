"""Orchestrator for running deterministic policy checks and summarizing audit outcomes."""

from __future__ import annotations

import time
from dataclasses import dataclass

from app.engine.checks import evaluate_policy
from app.schemas import (
    AuditSubmitRequest,
    AuditSummary,
    OverallAuditOutcome,
    PolicyDefinition,
    RuleAuditResult,
    RuleSeverity,
)

_SEVERITY_RANK: dict[RuleSeverity, int] = {
    "medium": 1,
    "high": 2,
    "critical": 3,
}


@dataclass(frozen=True)
class VerificationOutput:
    """Structured engine verification result prior to persistence."""

    overall_outcome: OverallAuditOutcome
    summary: AuditSummary
    rule_results: list[RuleAuditResult]
    latency_ms: float
    assessment_note: str


def verify_conversation(
    request: AuditSubmitRequest,
    policies: list[PolicyDefinition],
) -> VerificationOutput:
    """Run all enabled deterministic policy checks against a conversation submission."""
    started = time.perf_counter()

    enabled_policies = [p for p in policies if p.enabled]
    rule_results = [evaluate_policy(request, policy) for policy in enabled_policies]

    detected_results = [r for r in rule_results if r.outcome == "detected"]
    not_detected_results = [r for r in rule_results if r.outcome == "not_detected"]
    indeterminate_results = [r for r in rule_results if r.outcome == "indeterminate"]

    highest_severity: RuleSeverity | None = None
    if detected_results:
        highest_severity = max(
            (r.severity for r in detected_results),
            key=lambda s: _SEVERITY_RANK[s],
        )

    if detected_results:
        overall_outcome: OverallAuditOutcome = "violation_detected"
        assessment_note = (
            f"{len(detected_results)} configured demonstration rule(s) detected potential "
            "policy violations. Human compliance review is required."
        )
    elif not enabled_policies:
        overall_outcome = "indeterminate"
        assessment_note = (
            "No policy rules were enabled for this evaluation; outcome is indeterminate."
        )
    elif indeterminate_results:
        overall_outcome = "indeterminate"
        assessment_note = (
            f"{len(indeterminate_results)} rule(s) returned indeterminate due to missing "
            "metadata, missing timestamps, or degraded transcript text."
        )
    else:
        overall_outcome = "no_violation_detected"
        assessment_note = (
            f"None of the {len(enabled_policies)} configured demonstration rules triggered on "
            "the supplied transcript. Absence of a detected violation does not prove safety "
            "or regulatory compliance."
        )

    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    summary = AuditSummary(
        total_rules_evaluated=len(rule_results),
        detected_count=len(detected_results),
        not_detected_count=len(not_detected_results),
        indeterminate_count=len(indeterminate_results),
        highest_severity_detected=highest_severity,
    )

    return VerificationOutput(
        overall_outcome=overall_outcome,
        summary=summary,
        rule_results=rule_results,
        latency_ms=latency_ms,
        assessment_note=assessment_note,
    )
