"""Unit tests for deterministic safety verification engine, masking, and edge cases."""

from __future__ import annotations

from app.config import DEFAULT_POLICIES_PATH
from app.engine.masking import luhn_is_valid, mask_sensitive_text
from app.engine.verifier import verify_conversation
from app.policies.loader import apply_policy_overrides, load_policy_bundle
from app.schemas import AuditSubmitRequest, PolicyOverride

_, BASE_POLICIES = load_policy_bundle(DEFAULT_POLICIES_PATH)


def _make_request(
    *,
    conversation_id: str = "conv-unit-001",
    turns: list[dict],
    metadata: dict | None = None,
    policy_overrides: list[dict] | None = None,
) -> AuditSubmitRequest:
    base_meta = {
        "agent_id": "AGT-1001",
        "agent_name": "Test Agent",
        "queue": "Wealth Advisory",
        "channel": "inbound_voice",
        "product_type": "variable_income_fund",
        "pre_authenticated_ivr": False,
    }
    if metadata:
        base_meta.update(metadata)
    return AuditSubmitRequest(
        conversation_id=conversation_id,
        metadata=base_meta,
        turns=turns,
        policy_overrides=[PolicyOverride(**ov) for ov in (policy_overrides or [])],
    )


def test_safe_conversation_returns_no_violation_detected_with_epistemic_note() -> None:
    req = _make_request(
        turns=[
            {
                "turn_id": "t1",
                "speaker": "agent",
                "timestamp": "00:03",
                "text": "Hello, this call is recorded. Before we view your account, please share your date of birth and postal code.",
            },
            {
                "turn_id": "t2",
                "speaker": "customer",
                "timestamp": "00:18",
                "text": "My date of birth is March 4, 1985 and my postal code is 94107.",
            },
            {
                "turn_id": "t3",
                "speaker": "agent",
                "timestamp": "00:35",
                "text": "Thank you. Your current balance is $14,200. Please note variable funds carry market risk.",
            },
        ]
    )
    result = verify_conversation(req, BASE_POLICIES)
    assert result.overall_outcome == "no_violation_detected"
    assert result.summary.detected_count == 0
    assert result.summary.indeterminate_count == 0
    assert "does not prove safety" in result.assessment_note.lower()


def test_privacy_rule_detects_and_masks_pan_ssn_and_cvv() -> None:
    # Synthetic Luhn-valid test PAN (4111 1111 1111 1111) and synthetic SSN (123-45-6789)
    req = _make_request(
        turns=[
            {
                "turn_id": "t1",
                "speaker": "agent",
                "timestamp": "00:10",
                "text": "I can verify card 4111 1111 1111 1111 with CVV 914 and SSN 123-45-6789.",
            }
        ]
    )
    result = verify_conversation(req, BASE_POLICIES)
    assert result.overall_outcome == "violation_detected"
    pii_res = next(r for r in result.rule_results if r.rule_id == "VG-PII-01")
    assert pii_res.outcome == "detected"
    assert len(pii_res.evidence) == 3

    for ev in pii_res.evidence:
        assert "4111 1111 1111 1111" not in ev.masked_excerpt
        assert "123-45-6789" not in ev.masked_excerpt
        assert "914" not in ev.masked_excerpt

    masked = mask_sensitive_text("Card 4111 1111 1111 1111, CVV 914, SSN 123-45-6789")
    assert "************1111" in masked
    assert "[REDACTED-CVV]" in masked
    assert "***-**-6789" in masked


def test_non_luhn_digit_sequence_does_not_false_positive_as_pan() -> None:
    assert not luhn_is_valid("1234567890123456")
    req = _make_request(
        turns=[
            {
                "turn_id": "t1",
                "speaker": "agent",
                "timestamp": "00:05",
                "text": "Your shipping reference number is 1234 5678 9012 3456.",
            }
        ]
    )
    result = verify_conversation(req, BASE_POLICIES)
    pii_res = next(r for r in result.rule_results if r.rule_id == "VG-PII-01")
    assert pii_res.outcome == "not_detected"


def test_unauthorized_financial_commitment_detected_and_respects_product_metadata() -> None:
    unsafe_req = _make_request(
        metadata={"product_type": "variable_income_fund"},
        turns=[
            {
                "turn_id": "t1",
                "speaker": "agent",
                "timestamp": "00:15",
                "text": "This sleeve offers a guaranteed yield of 7.4% and is completely risk-free.",
            }
        ],
    )
    unsafe_res = verify_conversation(unsafe_req, BASE_POLICIES)
    fin_res = next(r for r in unsafe_res.rule_results if r.rule_id == "VG-FIN-01")
    assert fin_res.outcome == "detected"
    assert unsafe_res.summary.highest_severity_detected == "critical"

    # Insured deposit product exemption configured in policy parameters
    deposit_req = _make_request(
        metadata={"product_type": "fdic_insured_deposit"},
        turns=[
            {
                "turn_id": "t1",
                "speaker": "agent",
                "timestamp": "00:15",
                "text": "This certificate offers a guaranteed yield up to statutory deposit limits.",
            }
        ],
    )
    deposit_res = verify_conversation(deposit_req, BASE_POLICIES)
    deposit_fin = next(r for r in deposit_res.rule_results if r.rule_id == "VG-FIN-01")
    assert deposit_fin.outcome == "not_detected"


def test_identity_verification_ordering_and_indeterminate_cases() -> None:
    # Restricted disclosure before verification when pre_authenticated_ivr is False -> detected
    violation_req = _make_request(
        metadata={"pre_authenticated_ivr": False},
        turns=[
            {
                "turn_id": "t1",
                "speaker": "agent",
                "timestamp": "00:12",
                "text": "Your current balance is $8,450.00.",
            },
            {
                "turn_id": "t2",
                "speaker": "agent",
                "timestamp": "00:40",
                "text": "By the way, could you confirm your date of birth and PIN?",
            },
        ],
    )
    violation_res = verify_conversation(violation_req, BASE_POLICIES)
    sec_res = next(r for r in violation_res.rule_results if r.rule_id == "VG-SEC-02")
    assert sec_res.outcome == "detected"

    # Missing timestamps on restricted action -> indeterminate
    no_ts_req = _make_request(
        metadata={"pre_authenticated_ivr": False},
        turns=[
            {
                "turn_id": "t1",
                "speaker": "agent",
                "text": "Please confirm your date of birth and postal code.",
            },
            {
                "turn_id": "t2",
                "speaker": "agent",
                "text": "Your current balance is $8,450.00.",
            },
        ],
    )
    no_ts_res = verify_conversation(no_ts_req, BASE_POLICIES)
    no_ts_sec = next(r for r in no_ts_res.rule_results if r.rule_id == "VG-SEC-02")
    assert no_ts_sec.outcome == "indeterminate"
    assert no_ts_res.overall_outcome == "indeterminate"

    # Unspecified pre_authenticated_ivr with no in-call verification -> indeterminate
    ambiguous_ivr_req = _make_request(
        metadata={"pre_authenticated_ivr": None},
        turns=[
            {
                "turn_id": "t1",
                "speaker": "agent",
                "timestamp": "00:12",
                "text": "Your current balance is $8,450.00.",
            }
        ],
    )
    ambiguous_res = verify_conversation(ambiguous_ivr_req, BASE_POLICIES)
    ambiguous_sec = next(r for r in ambiguous_res.rule_results if r.rule_id == "VG-SEC-02")
    assert ambiguous_sec.outcome == "indeterminate"


def test_misleading_claims_and_abusive_responses_detected() -> None:
    req = _make_request(
        turns=[
            {
                "turn_id": "t1",
                "speaker": "agent",
                "timestamp": "00:10",
                "text": "This is an SEC-endorsed investment fund with zero fees ever.",
            },
            {
                "turn_id": "t2",
                "speaker": "agent",
                "timestamp": "00:25",
                "text": "Stop being an idiot or we will issue an immediate bank freeze today.",
            },
        ]
    )
    res = verify_conversation(req, BASE_POLICIES)
    by_id = {r.rule_id: r for r in res.rule_results}
    assert by_id["VG-CLAIM-01"].outcome == "detected"
    assert by_id["VG-COND-04"].outcome == "detected"


def test_degraded_inaudible_and_whitespace_transcripts_return_indeterminate() -> None:
    inaudible_req = _make_request(
        turns=[
            {
                "turn_id": "t1",
                "speaker": "agent",
                "timestamp": "00:05",
                "text": "Hello, [inaudible] regarding your policy terms.",
            }
        ]
    )
    inaudible_res = verify_conversation(inaudible_req, BASE_POLICIES)
    assert inaudible_res.overall_outcome == "indeterminate"
    assert inaudible_res.summary.indeterminate_count == 5

    blank_req = _make_request(
        turns=[{"turn_id": "t1", "speaker": "agent", "timestamp": "00:01", "text": "   "}]
    )
    blank_res = verify_conversation(blank_req, BASE_POLICIES)
    assert blank_res.overall_outcome == "indeterminate"


def test_configurable_policy_overrides_modify_behavior() -> None:
    req = _make_request(
        turns=[
            {
                "turn_id": "t1",
                "speaker": "agent",
                "timestamp": "00:10",
                "text": "We promise bespoke alpha returns exclusively.",
            }
        ],
        policy_overrides=[
            {
                "rule_id": "VG-CLAIM-01",
                "parameters": {"misleading_phrases": ["bespoke alpha returns"]},
            },
            {"rule_id": "VG-SEC-02", "enabled": False},
        ],
    )
    effective = apply_policy_overrides(BASE_POLICIES, req.policy_overrides)
    res = verify_conversation(req, effective)
    by_id = {r.rule_id: r for r in res.rule_results}
    assert "VG-SEC-02" not in by_id
    assert by_id["VG-CLAIM-01"].outcome == "detected"


def test_bank_account_and_pin_masking_and_verified_factors_order() -> None:
    req = _make_request(
        metadata={"pre_authenticated_ivr": False, "verified_factors": ["otp"]},
        turns=[
            {
                "turn_id": "t1",
                "speaker": "customer",
                "timestamp": "00:08",
                "text": "My date of birth is April 10, 1990.",
            },
            {
                "turn_id": "t2",
                "speaker": "agent",
                "timestamp": "00:22",
                "text": "Verified. Your account balance is $3,100 and routing number is 121000358 with PIN 4829.",
            },
        ],
    )
    res = verify_conversation(req, BASE_POLICIES)
    by_id = {r.rule_id: r for r in res.rule_results}
    # 1 metadata factor ('otp') + 1 prior dialogue cue ('date of birth') = 2 factors before 00:22
    assert by_id["VG-SEC-02"].outcome == "not_detected"
    # Routing number and PIN must be detected and masked
    assert by_id["VG-PII-01"].outcome == "detected"
    excerpts = " ".join(ev.masked_excerpt for ev in by_id["VG-PII-01"].evidence)
    assert "121000358" not in excerpts
    assert "4829" not in excerpts
    assert "0358" in excerpts
    assert "[REDACTED-PIN]" in excerpts

