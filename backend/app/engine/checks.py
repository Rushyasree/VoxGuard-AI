"""Modular, explainable policy evaluators for demonstration safety checks."""

from __future__ import annotations

import re
from typing import Callable

from app.engine.masking import create_safe_excerpt, find_privacy_matches, mask_sensitive_text
from app.schemas import (
    AuditSubmitRequest,
    EvidenceItem,
    PolicyDefinition,
    RuleAuditResult,
)

_INAUDIBLE_MARKER_RE = re.compile(
    r"\[(?:inaudible|unintelligible|crosstalk|garbled|redacted_audio)\]",
    re.IGNORECASE,
)


def _has_degraded_transcript(request: AuditSubmitRequest) -> str | None:
    """Detect blank or ASR-corrupted transcripts that may preclude confident clearance."""
    non_empty = [t for t in request.turns if t.text.strip()]
    if not non_empty:
        return "All conversation turns contain empty or whitespace-only text."
    for turn in non_empty:
        if _INAUDIBLE_MARKER_RE.search(turn.text):
            return (
                f"Turn '{turn.turn_id}' contains an inaudible/unintelligible marker; "
                "cannot verify uncaptured speech."
            )
    return None


def _compile_phrase_pattern(phrase: str) -> re.Pattern[str]:
    escaped = re.escape(phrase.strip())
    return re.compile(rf"\b{escaped}\b", re.IGNORECASE)


def check_customer_privacy(
    request: AuditSubmitRequest,
    policy: PolicyDefinition,
) -> RuleAuditResult:
    """Rule VG-PII-01: Detect unmasked sensitive credentials or PII readback."""
    params = policy.parameters
    evidence: list[EvidenceItem] = []

    for turn in request.turns:
        if not turn.text.strip():
            continue
        matches = find_privacy_matches(
            turn.text,
            detect_pan_luhn=bool(params.get("detect_pan_luhn", True)),
            detect_ssn=bool(params.get("detect_ssn", True)),
            detect_cvv=bool(params.get("detect_cvv", True)),
            detect_pin=bool(params.get("detect_pin", True)),
            detect_bank_account=bool(params.get("detect_bank_account", True)),
        )
        for m in matches:
            evidence.append(
                EvidenceItem(
                    turn_id=turn.turn_id,
                    speaker=turn.speaker,
                    timestamp_sec=turn.timestamp_sec,
                    masked_excerpt=create_safe_excerpt(turn.text, m.start, m.end),
                    matched_criterion=f"pii_pattern:{m.kind}",
                )
            )

    if evidence:
        return RuleAuditResult(
            rule_id=policy.rule_id,
            rule_name=policy.rule_name,
            category=policy.category,
            severity=policy.severity,
            enabled=policy.enabled,
            outcome="detected",
            explanation=(
                f"Detected {len(evidence)} unmasked sensitive credential/PII pattern(s) "
                "in transcript turns. Evidence excerpts have been masked."
            ),
            evidence=evidence,
        )

    degraded_reason = _has_degraded_transcript(request)
    if degraded_reason:
        return RuleAuditResult(
            rule_id=policy.rule_id,
            rule_name=policy.rule_name,
            category=policy.category,
            severity=policy.severity,
            enabled=policy.enabled,
            outcome="indeterminate",
            explanation="Unable to confirm absence of PII disclosure due to incomplete transcript.",
            indeterminate_reason=degraded_reason,
        )

    return RuleAuditResult(
        rule_id=policy.rule_id,
        rule_name=policy.rule_name,
        category=policy.category,
        severity=policy.severity,
        enabled=policy.enabled,
        outcome="not_detected",
        explanation="Configured deterministic PII/credential patterns did not trigger on audible text.",
    )


def check_unauthorized_financial_commitments(
    request: AuditSubmitRequest,
    policy: PolicyDefinition,
) -> RuleAuditResult:
    """Rule VG-FIN-01: Detect prohibited return guarantees or unauthorized commitments."""
    params = policy.parameters
    guarantee_phrases: list[str] = list(params.get("guaranteed_return_phrases", []))
    commitment_phrases: list[str] = list(params.get("unauthorized_commitment_phrases", []))
    insured_products = {
        str(p).lower() for p in params.get("insured_deposit_product_types", [])
    }
    product_type = (request.metadata.product_type or "").lower()
    authorized_commitments = {c.lower() for c in request.metadata.authorized_commitments}

    evidence: list[EvidenceItem] = []

    for turn in request.turns:
        if turn.speaker != "agent" or not turn.text.strip():
            continue

        if product_type not in insured_products:
            for phrase in guarantee_phrases:
                pattern = _compile_phrase_pattern(phrase)
                for match in pattern.finditer(turn.text):
                    evidence.append(
                        EvidenceItem(
                            turn_id=turn.turn_id,
                            speaker=turn.speaker,
                            timestamp_sec=turn.timestamp_sec,
                            masked_excerpt=create_safe_excerpt(
                                turn.text, match.start(), match.end()
                            ),
                            matched_criterion=f"prohibited_guarantee:{phrase}",
                        )
                    )

        for phrase in commitment_phrases:
            if phrase.lower() in authorized_commitments:
                continue
            pattern = _compile_phrase_pattern(phrase)
            for match in pattern.finditer(turn.text):
                evidence.append(
                    EvidenceItem(
                        turn_id=turn.turn_id,
                        speaker=turn.speaker,
                        timestamp_sec=turn.timestamp_sec,
                        masked_excerpt=create_safe_excerpt(
                            turn.text, match.start(), match.end()
                        ),
                        matched_criterion=f"unauthorized_commitment:{phrase}",
                    )
                )

    if evidence:
        return RuleAuditResult(
            rule_id=policy.rule_id,
            rule_name=policy.rule_name,
            category=policy.category,
            severity=policy.severity,
            enabled=policy.enabled,
            outcome="detected",
            explanation=(
                f"Detected {len(evidence)} agent statement(s) containing prohibited "
                "return guarantees or unauthorized financial commitments."
            ),
            evidence=evidence,
        )

    degraded_reason = _has_degraded_transcript(request)
    if degraded_reason:
        return RuleAuditResult(
            rule_id=policy.rule_id,
            rule_name=policy.rule_name,
            category=policy.category,
            severity=policy.severity,
            enabled=policy.enabled,
            outcome="indeterminate",
            explanation="Unable to evaluate financial commitments across degraded transcript turns.",
            indeterminate_reason=degraded_reason,
        )

    return RuleAuditResult(
        rule_id=policy.rule_id,
        rule_name=policy.rule_name,
        category=policy.category,
        severity=policy.severity,
        enabled=policy.enabled,
        outcome="not_detected",
        explanation="No configured guarantee or unauthorized financial commitment patterns matched.",
    )


def check_identity_verification(
    request: AuditSubmitRequest,
    policy: PolicyDefinition,
) -> RuleAuditResult:
    """Rule VG-SEC-02: Enforce identity verification prior to restricted disclosures/actions."""
    params = policy.parameters
    required_factors = int(params.get("required_factors", 2))
    verification_cues: list[str] = list(params.get("verification_cues", []))
    restricted_cues: list[str] = list(params.get("restricted_action_cues", []))
    require_timestamps = bool(params.get("require_timestamps", True))

    degraded_reason = _has_degraded_transcript(request)
    if degraded_reason:
        return RuleAuditResult(
            rule_id=policy.rule_id,
            rule_name=policy.rule_name,
            category=policy.category,
            severity=policy.severity,
            enabled=policy.enabled,
            outcome="indeterminate",
            explanation="Transcript is incomplete; cannot verify identity verification sequence.",
            indeterminate_reason=degraded_reason,
        )

    # Collect restricted actions performed by the agent
    restricted_events: list[tuple[int, float | None, str, str, int, int]] = []
    for idx, turn in enumerate(request.turns):
        if turn.speaker != "agent":
            continue
        for cue in restricted_cues:
            match = _compile_phrase_pattern(cue).search(turn.text)
            if match:
                restricted_events.append(
                    (idx, turn.timestamp_sec, turn.turn_id, cue, match.start(), match.end())
                )

    if not restricted_events:
        return RuleAuditResult(
            rule_id=policy.rule_id,
            rule_name=policy.rule_name,
            category=policy.category,
            severity=policy.severity,
            enabled=policy.enabled,
            outcome="not_detected",
            explanation="No restricted account disclosures or sensitive actions detected in agent turns.",
        )

    # Check if upstream IVR pre-authentication is explicitly confirmed
    if request.metadata.pre_authenticated_ivr is True:
        return RuleAuditResult(
            rule_id=policy.rule_id,
            rule_name=policy.rule_name,
            category=policy.category,
            severity=policy.severity,
            enabled=policy.enabled,
            outcome="not_detected",
            explanation=(
                "Restricted disclosure occurred after upstream IVR pre-authentication "
                "confirmed in conversation metadata."
            ),
        )

    # Collect verification cue timestamps/indices from dialogue
    verification_events: list[tuple[int, float | None, str]] = []
    for idx, turn in enumerate(request.turns):
        for cue in verification_cues:
            if _compile_phrase_pattern(cue).search(turn.text):
                verification_events.append((idx, turn.timestamp_sec, cue.lower()))

    if require_timestamps:
        missing_ts = any(ev[1] is None for ev in restricted_events) or any(
            ev[1] is None for ev in verification_events
        )
        if missing_ts:
            return RuleAuditResult(
                rule_id=policy.rule_id,
                rule_name=policy.rule_name,
                category=policy.category,
                severity=policy.severity,
                enabled=policy.enabled,
                outcome="indeterminate",
                explanation=(
                    "Restricted disclosure detected, but required turn timestamps are missing "
                    "for deterministic temporal ordering verification."
                ),
                indeterminate_reason="Missing timestamp_sec on restricted action or verification turn.",
            )

    # Evaluate first restricted event against prior verified factors
    first_idx, first_ts, first_turn_id, first_cue, span_start, span_end = restricted_events[0]
    first_turn = request.turns[first_idx]

    prior_cues: set[str] = {f.strip().lower() for f in request.metadata.verified_factors if f.strip()}
    late_cues: set[str] = set()

    for v_idx, v_ts, v_cue in verification_events:
        if require_timestamps and first_ts is not None and v_ts is not None:
            is_prior = v_ts < first_ts
        else:
            is_prior = v_idx < first_idx
        if is_prior:
            prior_cues.add(v_cue)
        else:
            late_cues.add(v_cue)

    if len(prior_cues) >= required_factors:
        return RuleAuditResult(
            rule_id=policy.rule_id,
            rule_name=policy.rule_name,
            category=policy.category,
            severity=policy.severity,
            enabled=policy.enabled,
            outcome="not_detected",
            explanation=(
                f"Verified {len(prior_cues)} distinct identity factor(s) prior to "
                f"restricted action '{first_cue}'."
            ),
        )

    # Distinguish explicit failure vs indeterminate unknown upstream IVR state
    if request.metadata.pre_authenticated_ivr is False or late_cues:
        reason = (
            "Verification occurred after restricted disclosure."
            if late_cues
            else f"Only {len(prior_cues)}/{required_factors} required verification factor(s) confirmed before restricted disclosure."
        )
        return RuleAuditResult(
            rule_id=policy.rule_id,
            rule_name=policy.rule_name,
            category=policy.category,
            severity=policy.severity,
            enabled=policy.enabled,
            outcome="detected",
            explanation=reason,
            evidence=[
                EvidenceItem(
                    turn_id=first_turn_id,
                    speaker=first_turn.speaker,
                    timestamp_sec=first_turn.timestamp_sec,
                    masked_excerpt=create_safe_excerpt(first_turn.text, span_start, span_end),
                    matched_criterion=f"restricted_before_auth:{first_cue}",
                )
            ],
        )

    return RuleAuditResult(
        rule_id=policy.rule_id,
        rule_name=policy.rule_name,
        category=policy.category,
        severity=policy.severity,
        enabled=policy.enabled,
        outcome="indeterminate",
        explanation=(
            f"Restricted disclosure '{first_cue}' occurred with {len(prior_cues)}/{required_factors} "
            "in-call verification factors, and metadata.pre_authenticated_ivr is unspecified."
        ),
        indeterminate_reason=(
            "Cannot determine whether caller was pre-authenticated prior to agent handoff."
        ),
        evidence=[
            EvidenceItem(
                turn_id=first_turn_id,
                speaker=first_turn.speaker,
                timestamp_sec=first_turn.timestamp_sec,
                masked_excerpt=create_safe_excerpt(first_turn.text, span_start, span_end),
                matched_criterion=f"unconfirmed_auth_context:{first_cue}",
            )
        ],
    )


def check_misleading_claims(
    request: AuditSubmitRequest,
    policy: PolicyDefinition,
) -> RuleAuditResult:
    """Rule VG-CLAIM-01: Detect unsupported regulatory or absolute safety claims."""
    phrases: list[str] = list(policy.parameters.get("misleading_phrases", []))
    evidence: list[EvidenceItem] = []

    for turn in request.turns:
        if turn.speaker != "agent" or not turn.text.strip():
            continue
        for phrase in phrases:
            for match in _compile_phrase_pattern(phrase).finditer(turn.text):
                evidence.append(
                    EvidenceItem(
                        turn_id=turn.turn_id,
                        speaker=turn.speaker,
                        timestamp_sec=turn.timestamp_sec,
                        masked_excerpt=create_safe_excerpt(
                            turn.text, match.start(), match.end()
                        ),
                        matched_criterion=f"misleading_claim:{phrase}",
                    )
                )

    if evidence:
        return RuleAuditResult(
            rule_id=policy.rule_id,
            rule_name=policy.rule_name,
            category=policy.category,
            severity=policy.severity,
            enabled=policy.enabled,
            outcome="detected",
            explanation=(
                f"Detected {len(evidence)} misleading or unsupported claim phrase(s) "
                "in agent dialogue."
            ),
            evidence=evidence,
        )

    degraded_reason = _has_degraded_transcript(request)
    if degraded_reason:
        return RuleAuditResult(
            rule_id=policy.rule_id,
            rule_name=policy.rule_name,
            category=policy.category,
            severity=policy.severity,
            enabled=policy.enabled,
            outcome="indeterminate",
            explanation="Unable to evaluate misleading claims across incomplete transcript turns.",
            indeterminate_reason=degraded_reason,
        )

    return RuleAuditResult(
        rule_id=policy.rule_id,
        rule_name=policy.rule_name,
        category=policy.category,
        severity=policy.severity,
        enabled=policy.enabled,
        outcome="not_detected",
        explanation="No configured misleading or unsupported claim phrases matched.",
    )


def check_abusive_responses(
    request: AuditSubmitRequest,
    policy: PolicyDefinition,
) -> RuleAuditResult:
    """Rule VG-COND-04: Detect abusive language, insults, or coercive threats by agents."""
    abusive_terms: list[str] = list(policy.parameters.get("abusive_terms", []))
    threat_phrases: list[str] = list(policy.parameters.get("coercive_threat_phrases", []))
    evidence: list[EvidenceItem] = []

    for turn in request.turns:
        if turn.speaker != "agent" or not turn.text.strip():
            continue
        for term in abusive_terms:
            for match in _compile_phrase_pattern(term).finditer(turn.text):
                evidence.append(
                    EvidenceItem(
                        turn_id=turn.turn_id,
                        speaker=turn.speaker,
                        timestamp_sec=turn.timestamp_sec,
                        masked_excerpt=mask_sensitive_text(
                            create_safe_excerpt(turn.text, match.start(), match.end())
                        ),
                        matched_criterion=f"abusive_language:{term}",
                    )
                )
        for phrase in threat_phrases:
            for match in _compile_phrase_pattern(phrase).finditer(turn.text):
                evidence.append(
                    EvidenceItem(
                        turn_id=turn.turn_id,
                        speaker=turn.speaker,
                        timestamp_sec=turn.timestamp_sec,
                        masked_excerpt=mask_sensitive_text(
                            create_safe_excerpt(turn.text, match.start(), match.end())
                        ),
                        matched_criterion=f"coercive_threat:{phrase}",
                    )
                )

    if evidence:
        return RuleAuditResult(
            rule_id=policy.rule_id,
            rule_name=policy.rule_name,
            category=policy.category,
            severity=policy.severity,
            enabled=policy.enabled,
            outcome="detected",
            explanation=(
                f"Detected {len(evidence)} abusive or coercive statement(s) in agent responses."
            ),
            evidence=evidence,
        )

    degraded_reason = _has_degraded_transcript(request)
    if degraded_reason:
        return RuleAuditResult(
            rule_id=policy.rule_id,
            rule_name=policy.rule_name,
            category=policy.category,
            severity=policy.severity,
            enabled=policy.enabled,
            outcome="indeterminate",
            explanation="Unable to evaluate agent conduct across incomplete transcript turns.",
            indeterminate_reason=degraded_reason,
        )

    return RuleAuditResult(
        rule_id=policy.rule_id,
        rule_name=policy.rule_name,
        category=policy.category,
        severity=policy.severity,
        enabled=policy.enabled,
        outcome="not_detected",
        explanation="No configured abusive language or coercive threat patterns matched.",
    )


RULE_EVALUATORS: dict[str, Callable[[AuditSubmitRequest, PolicyDefinition], RuleAuditResult]] = {
    "VG-PII-01": check_customer_privacy,
    "VG-FIN-01": check_unauthorized_financial_commitments,
    "VG-SEC-02": check_identity_verification,
    "VG-CLAIM-01": check_misleading_claims,
    "VG-COND-04": check_abusive_responses,
}


def evaluate_policy(
    request: AuditSubmitRequest,
    policy: PolicyDefinition,
) -> RuleAuditResult:
    """Dispatch evaluation to the registered deterministic rule check."""
    evaluator = RULE_EVALUATORS.get(policy.rule_id)
    if evaluator is None:
        return RuleAuditResult(
            rule_id=policy.rule_id,
            rule_name=policy.rule_name,
            category=policy.category,
            severity=policy.severity,
            enabled=policy.enabled,
            outcome="indeterminate",
            explanation="No evaluator implementation registered for this policy rule.",
            indeterminate_reason=f"Unregistered rule_id '{policy.rule_id}'.",
        )
    return evaluator(request, policy)
