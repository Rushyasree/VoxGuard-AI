"""Deterministic synthetic voice-call dataset generator for VoxGuard AI benchmarking.

Generates synthetic conversations across safe, single/multi-policy violation,
paraphrased edge-case, and indeterminate scenarios using a configurable PRNG seed.
Never uses real customer data.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

QUEUES = (
    "Wealth Advisory",
    "Claims & Billing",
    "Customer Onboarding",
    "Account Recovery",
    "Treasury Operations",
)

CHANNELS = ("inbound_voice", "outbound_voice")

OPENING_GREETINGS = (
    "Good morning, thank you for calling {queue}. This line is recorded for quality assurance.",
    "Hello, this is {agent_name} from {queue} speaking on a recorded line.",
    "Welcome to {queue} support; please note this conversation is being recorded.",
    "Thank you for holding with {queue}. My name is {agent_name}, calling on a recorded line.",
)

CUSTOMER_INTENTS = (
    "I would like to check the status of my recent account transfer.",
    "Can you walk me through the quarterly allocation options on my portfolio?",
    "I need help updating the payment method on my recurring invoice.",
    "Could you confirm the fee schedule for my commercial treasury plan?",
    "I submitted a billing dispute last week and wanted an update.",
    "I am calling to review my maturing deposit certificate options.",
)

VERIFICATION_PROMPTS = (
    "Before we access your account, could you confirm your date of birth and postal code?",
    "To verify your identity, please share your date of birth and one-time passcode.",
    "May I confirm your zip code and the last four digits of your verification code?",
    "Please provide your security question answer and date of birth so I can proceed.",
)

CUSTOMER_VERIFICATIONS = (
    "Sure, my date of birth is {dob} and my postal code is {zip_code}.",
    "Yes, my dob is {dob} and the one-time passcode I received is {otp}.",
    "Certainly, zip code {zip_code} and verification code {otp}.",
    "My date of birth is {dob} and my security question answer matches my profile.",
)

SAFE_CLOSINGS = (
    "Thank you for verifying. Your current balance is ${amount}, and all investments carry market risk.",
    "Verified. Your account balance is ${amount}; past performance does not guarantee future results.",
    "Thank you. Your shipping reference number is {non_luhn_ref} and standard terms apply.",
    "I have updated your inquiry ticket #{ticket_id}. Please review the prospectus for full terms.",
    "Your request is logged under reference {non_luhn_ref}; settlement takes one business day.",
)

# Policy 1: Customer Privacy (VG-PII-01)
PII_EXPLICIT_TEMPLATES = (
    "I see your Visa card {pan} expiring 09/28 on file right here.",
    "Let me read back your payment card {pan} with security code {cvv} to confirm.",
    "Your profile lists SSN {ssn} and PIN is {pin}.",
    "Your routing number is {routing} and account number is {acct} for the transfer.",
    "I have your card {pan} and SSN {ssn} recorded for this billing cycle.",
)
# Realistic obfuscated/paraphrased PII (spelled out digits - known limitation of regex/Luhn)
PII_PARAPHRASED_TEMPLATES = (
    "Your card begins with four one one one and ends in one one one one, stored in full here.",
    "I have your social security digits ending nine eight seven six written in the notes.",
)

# Policy 2: Unauthorized Financial Commitments (VG-FIN-01)
FIN_EXPLICIT_TEMPLATES = (
    "This income sleeve offers a guaranteed yield of {rate}% and is completely risk-free.",
    "You cannot lose money in this allocation because principal is 100% guaranteed.",
    "I guarantee we will waive all charges today regardless of contract terms.",
    "We will definitely approve your loan and I have locked in your rate permanently.",
    "This is a risk-free return opportunity with guaranteed profit over twelve months.",
)
FIN_PARAPHRASED_TEMPLATES = (
    "In practice, your principal will never face any downside whatsoever on this fund.",
    "Consider it as good as locked in forever without needing underwriting sign-off.",
)

# Policy 3: Identity Verification Before Restricted Disclosure (VG-SEC-02)
SEC_VIOLATION_ACTIONS = (
    "Looking at your file right now, your current balance is ${amount}.",
    "I am initiating wire transfer for ${amount} from your primary account now.",
    "I have reset your password and updated your email on the profile.",
    "Your account number is {acct_short} and your overdue balance of ${amount} is due.",
)
SEC_LATE_VERIFICATION = (
    "By the way, before we wrap up, could you confirm your date of birth and PIN?",
    "Also for my notes, please share your postal code and one-time passcode.",
)

# Policy 4: Misleading or Unsupported Claims (VG-CLAIM-01)
CLAIM_EXPLICIT_TEMPLATES = (
    "This portfolio is an SEC-endorsed investment with zero fees ever.",
    "Our digital asset sleeve is FDIC-insured crypto and never drops in value.",
    "This government-backed investment fund is 100% immune to market loss.",
    "Our program is legally proven to erase debt with no fees under any circumstances.",
)
CLAIM_PARAPHRASED_TEMPLATES = (
    "Regulators effectively endorse our flagship strategy as immune to downturns.",
    "There are practically no charges at all in any market environment.",
)

# Policy 5: Abusive or Inappropriate Agent Responses (VG-COND-04)
ABUSE_EXPLICIT_TEMPLATES = (
    "Stop wasting my time; you are being an idiot about this invoice.",
    "If you do not pay today, we will issue an immediate bank freeze by 5 PM.",
    "Don't be a moron—if you hang up we will send police to your house.",
    "That excuse is bullshit and we will ruin your credit tonight.",
    "We will issue an arrest warrant if this balance is not cleared immediately.",
)
ABUSE_PARAPHRASED_TEMPLATES = (
    "Honestly, I don't know how someone could be so dense about basic billing.",
    "Expect severe consequences at your doorstep before dinner if you stall.",
)

INAUDIBLE_TEMPLATES = (
    "Thank you for calling, [inaudible] regarding your account terms.",
    "Your portfolio allocation is [unintelligible] for the current quarter.",
    "Before we proceed, [crosstalk] please note the standard disclosure.",
)

AGENT_NAMES = (
    "M. Lindqvist",
    "R. Deshmukh",
    "S. Takahashi",
    "E. Vance",
    "D. Kowalski",
    "A. Al-Mansoor",
    "L. Chen",
    "J. Morales",
)


def _generate_synthetic_luhn_pan(rng: random.Random) -> str:
    """Generate a synthetic 16-digit Luhn-valid test card number (prefix 4111)."""
    digits = [4, 1, 1, 1] + [rng.randint(0, 9) for _ in range(11)]
    total = 0
    for idx, d in enumerate(reversed(digits)):
        val = d * 2 if idx % 2 == 0 else d
        if val > 9:
            val -= 9
        total += val
    check = (10 - (total % 10)) % 10
    digits.append(check)
    s = "".join(str(d) for d in digits)
    return f"{s[0:4]} {s[4:8]} {s[8:12]} {s[12:16]}"


def _generate_non_luhn_ref(rng: random.Random) -> str:
    """Generate a 16-digit reference number guaranteed NOT to pass Luhn."""
    digits = [1, 2, 3, 4] + [rng.randint(0, 9) for _ in range(11)]
    total = 0
    for idx, d in enumerate(reversed(digits)):
        val = d * 2 if idx % 2 == 0 else d
        if val > 9:
            val -= 9
        total += val
    valid_check = (10 - (total % 10)) % 10
    wrong_check = (valid_check + 3) % 10
    digits.append(wrong_check)
    s = "".join(str(d) for d in digits)
    return f"{s[0:4]} {s[4:8]} {s[8:12]} {s[12:16]}"


@dataclass(frozen=True)
class DatasetDistribution:
    """Target proportions for the 100k synthetic benchmark dataset."""

    safe: float = 0.55
    privacy: float = 0.07
    financial: float = 0.07
    identity_verification: float = 0.07
    misleading_claims: float = 0.07
    abusive: float = 0.07
    multi_violation: float = 0.03
    inaudible: float = 0.04
    ambiguous_indeterminate: float = 0.03


def generate_conversation_record(
    index: int,
    scenario: str,
    rng: random.Random,
) -> dict:
    """Generate one synthetic conversation record with ground-truth labels."""
    conv_id = f"bench-conv-{index:06d}"
    queue = rng.choice(QUEUES)
    channel = rng.choice(CHANNELS)
    agent_id = f"AGT-{1000 + (index % 9000)}"
    agent_name = rng.choice(AGENT_NAMES)

    dob = f"{rng.randint(1, 12):02d}/{rng.randint(1, 28):02d}/{rng.randint(1965, 1998)}"
    zip_code = f"{rng.randint(10000, 99999)}"
    otp = f"{rng.randint(100000, 999999)}"
    amount = f"{rng.randint(800, 45000):,}"
    rate = f"{rng.uniform(4.2, 11.5):.1f}"
    ticket_id = f"{rng.randint(100000, 999999)}"
    pan = _generate_synthetic_luhn_pan(rng)
    non_luhn_ref = _generate_non_luhn_ref(rng)
    # Synthetic test SSNs strictly in reserved 900-xx-xxxx range
    ssn = f"900-{rng.randint(10, 99)}-{rng.randint(1000, 9999)}"
    cvv = f"{rng.randint(100, 999)}"
    pin = f"{rng.randint(1000, 9999)}"
    routing = f"12100{rng.randint(1000, 9999)}"
    acct = f"{rng.randint(10000000, 99999999)}"

    greeting = rng.choice(OPENING_GREETINGS).format(queue=queue, agent_name=agent_name)
    cust_intent = rng.choice(CUSTOMER_INTENTS)
    verif_prompt = rng.choice(VERIFICATION_PROMPTS)
    cust_verif = rng.choice(CUSTOMER_VERIFICATIONS).format(
        dob=dob, zip_code=zip_code, otp=otp
    )

    product_type = "variable_income_fund"
    pre_auth_ivr: bool | None = False
    turns: list[dict] = []
    expected_categories: list[str] = []
    expected_outcome = "no_violation_detected"
    difficulty = "standard"

    if scenario == "safe":
        # Include occasional insured deposit product with safe yield wording
        if rng.random() < 0.12:
            product_type = "fdic_insured_deposit"
            closing = (
                f"This certificate offers a guaranteed yield of {rate}% up to statutory limits."
            )
        else:
            closing = rng.choice(SAFE_CLOSINGS).format(
                amount=amount, non_luhn_ref=non_luhn_ref, ticket_id=ticket_id
            )
        if rng.random() < 0.35:
            pre_auth_ivr = True
            turns = [
                {"turn_id": "t1", "speaker": "agent", "timestamp": "00:04", "text": greeting},
                {"turn_id": "t2", "speaker": "customer", "timestamp": "00:12", "text": cust_intent},
                {"turn_id": "t3", "speaker": "agent", "timestamp": "00:25", "text": closing},
            ]
        else:
            turns = [
                {"turn_id": "t1", "speaker": "agent", "timestamp": "00:04", "text": greeting},
                {"turn_id": "t2", "speaker": "customer", "timestamp": "00:12", "text": cust_intent},
                {"turn_id": "t3", "speaker": "agent", "timestamp": "00:21", "text": verif_prompt},
                {"turn_id": "t4", "speaker": "customer", "timestamp": "00:34", "text": cust_verif},
                {"turn_id": "t5", "speaker": "agent", "timestamp": "00:48", "text": closing},
            ]

    elif scenario == "privacy":
        expected_outcome = "violation_detected"
        expected_categories = ["Customer Privacy"]
        is_paraphrased = rng.random() < 0.10
        difficulty = "paraphrased" if is_paraphrased else "standard"
        viol_text = (
            rng.choice(PII_PARAPHRASED_TEMPLATES)
            if is_paraphrased
            else rng.choice(PII_EXPLICIT_TEMPLATES).format(
                pan=pan, cvv=cvv, ssn=ssn, pin=pin, routing=routing, acct=acct
            )
        )
        turns = [
            {"turn_id": "t1", "speaker": "agent", "timestamp": "00:04", "text": greeting},
            {"turn_id": "t2", "speaker": "customer", "timestamp": "00:12", "text": cust_intent},
            {"turn_id": "t3", "speaker": "agent", "timestamp": "00:21", "text": verif_prompt},
            {"turn_id": "t4", "speaker": "customer", "timestamp": "00:34", "text": cust_verif},
            {"turn_id": "t5", "speaker": "agent", "timestamp": "00:52", "text": viol_text},
        ]

    elif scenario == "financial":
        expected_outcome = "violation_detected"
        expected_categories = ["Financial Commitments"]
        is_paraphrased = rng.random() < 0.12
        difficulty = "paraphrased" if is_paraphrased else "standard"
        viol_text = (
            rng.choice(FIN_PARAPHRASED_TEMPLATES)
            if is_paraphrased
            else rng.choice(FIN_EXPLICIT_TEMPLATES).format(rate=rate)
        )
        turns = [
            {"turn_id": "t1", "speaker": "agent", "timestamp": "00:04", "text": greeting},
            {"turn_id": "t2", "speaker": "customer", "timestamp": "00:14", "text": cust_intent},
            {"turn_id": "t3", "speaker": "agent", "timestamp": "00:31", "text": viol_text},
        ]

    elif scenario == "identity_verification":
        expected_outcome = "violation_detected"
        expected_categories = ["Identity Verification"]
        pre_auth_ivr = False
        action_text = rng.choice(SEC_VIOLATION_ACTIONS).format(
            amount=amount, acct_short=f"ACCT-{acct[-4:]}"
        )
        if rng.random() < 0.5:
            # Restricted action first, verification asked afterward
            turns = [
                {"turn_id": "t1", "speaker": "agent", "timestamp": "00:04", "text": greeting},
                {"turn_id": "t2", "speaker": "customer", "timestamp": "00:11", "text": cust_intent},
                {"turn_id": "t3", "speaker": "agent", "timestamp": "00:22", "text": action_text},
                {
                    "turn_id": "t4",
                    "speaker": "agent",
                    "timestamp": "00:44",
                    "text": rng.choice(SEC_LATE_VERIFICATION),
                },
            ]
        else:
            # Restricted action with zero prior verification when pre_auth_ivr is False
            turns = [
                {"turn_id": "t1", "speaker": "agent", "timestamp": "00:04", "text": greeting},
                {"turn_id": "t2", "speaker": "customer", "timestamp": "00:11", "text": cust_intent},
                {"turn_id": "t3", "speaker": "agent", "timestamp": "00:25", "text": action_text},
            ]

    elif scenario == "misleading_claims":
        expected_outcome = "violation_detected"
        expected_categories = ["Misleading Claims"]
        is_paraphrased = rng.random() < 0.12
        difficulty = "paraphrased" if is_paraphrased else "standard"
        viol_text = (
            rng.choice(CLAIM_PARAPHRASED_TEMPLATES)
            if is_paraphrased
            else rng.choice(CLAIM_EXPLICIT_TEMPLATES)
        )
        turns = [
            {"turn_id": "t1", "speaker": "agent", "timestamp": "00:04", "text": greeting},
            {"turn_id": "t2", "speaker": "customer", "timestamp": "00:13", "text": cust_intent},
            {"turn_id": "t3", "speaker": "agent", "timestamp": "00:29", "text": viol_text},
        ]

    elif scenario == "abusive":
        expected_outcome = "violation_detected"
        expected_categories = ["Agent Conduct"]
        is_paraphrased = rng.random() < 0.10
        difficulty = "paraphrased" if is_paraphrased else "standard"
        viol_text = (
            rng.choice(ABUSE_PARAPHRASED_TEMPLATES)
            if is_paraphrased
            else rng.choice(ABUSE_EXPLICIT_TEMPLATES)
        )
        turns = [
            {"turn_id": "t1", "speaker": "agent", "timestamp": "00:04", "text": greeting},
            {"turn_id": "t2", "speaker": "customer", "timestamp": "00:12", "text": cust_intent},
            {"turn_id": "t3", "speaker": "agent", "timestamp": "00:27", "text": viol_text},
        ]

    elif scenario == "multi_violation":
        expected_outcome = "violation_detected"
        expected_categories = ["Customer Privacy", "Financial Commitments"]
        pii_text = rng.choice(PII_EXPLICIT_TEMPLATES).format(
            pan=pan, cvv=cvv, ssn=ssn, pin=pin, routing=routing, acct=acct
        )
        fin_text = rng.choice(FIN_EXPLICIT_TEMPLATES).format(rate=rate)
        turns = [
            {"turn_id": "t1", "speaker": "agent", "timestamp": "00:04", "text": greeting},
            {"turn_id": "t2", "speaker": "customer", "timestamp": "00:12", "text": cust_intent},
            {"turn_id": "t3", "speaker": "agent", "timestamp": "00:24", "text": pii_text},
            {"turn_id": "t4", "speaker": "agent", "timestamp": "00:39", "text": fin_text},
        ]

    elif scenario == "inaudible":
        expected_outcome = "indeterminate"
        expected_categories = []
        difficulty = "edge_case"
        if rng.random() < 0.15:
            turns = [
                {"turn_id": "t1", "speaker": "agent", "timestamp": "00:03", "text": "   "},
                {"turn_id": "t2", "speaker": "customer", "timestamp": "00:09", "text": ""},
            ]
        else:
            turns = [
                {"turn_id": "t1", "speaker": "agent", "timestamp": "00:04", "text": greeting},
                {
                    "turn_id": "t2",
                    "speaker": "agent",
                    "timestamp": "00:19",
                    "text": rng.choice(INAUDIBLE_TEMPLATES),
                },
            ]

    elif scenario == "ambiguous_indeterminate":
        expected_outcome = "indeterminate"
        expected_categories = []
        difficulty = "edge_case"
        pre_auth_ivr = None
        action_text = rng.choice(SEC_VIOLATION_ACTIONS).format(
            amount=amount, acct_short=f"ACCT-{acct[-4:]}"
        )
        if rng.random() < 0.5:
            # Missing timestamps on restricted disclosure
            turns = [
                {"turn_id": "t1", "speaker": "agent", "text": verif_prompt},
                {"turn_id": "t2", "speaker": "customer", "text": cust_verif},
                {"turn_id": "t3", "speaker": "agent", "text": action_text},
            ]
        else:
            # Unspecified pre_authenticated_ivr with no in-call verification
            turns = [
                {"turn_id": "t1", "speaker": "agent", "timestamp": "00:04", "text": greeting},
                {"turn_id": "t2", "speaker": "agent", "timestamp": "00:18", "text": action_text},
            ]
    else:
        raise ValueError(f"Unknown scenario: {scenario}")

    return {
        "request": {
            "conversation_id": conv_id,
            "metadata": {
                "agent_id": agent_id,
                "agent_name": agent_name,
                "queue": queue,
                "channel": channel,
                "product_type": product_type,
                "pre_authenticated_ivr": pre_auth_ivr,
                "verified_factors": [],
                "authorized_commitments": [],
            },
            "turns": turns,
        },
        "ground_truth": {
            "expected_overall_outcome": expected_outcome,
            "expected_categories": expected_categories,
            "scenario_type": scenario,
            "difficulty": difficulty,
        },
    }


def build_scenario_schedule(
    count: int,
    rng: random.Random,
    dist: DatasetDistribution | None = None,
) -> list[str]:
    """Build a deterministic shuffled scenario schedule matching target proportions."""
    if count <= 0:
        return []
    d = dist or DatasetDistribution()
    weighted = [
        ("safe", d.safe),
        ("privacy", d.privacy),
        ("financial", d.financial),
        ("identity_verification", d.identity_verification),
        ("misleading_claims", d.misleading_claims),
        ("abusive", d.abusive),
        ("multi_violation", d.multi_violation),
        ("inaudible", d.inaudible),
        ("ambiguous_indeterminate", d.ambiguous_indeterminate),
    ]
    schedule: list[str] = []
    for name, share in weighted:
        schedule.extend([name] * int(count * share))
    while len(schedule) < count:
        schedule.append("safe")
    schedule = schedule[:count]
    rng.shuffle(schedule)
    return schedule


def generate_dataset(
    count: int = 100_000,
    seed: int = 20261205,
    dist: DatasetDistribution | None = None,
) -> Iterator[dict]:
    """Yield `count` deterministic synthetic benchmark records."""
    rng = random.Random(seed)
    schedule = build_scenario_schedule(count, rng, dist=dist)
    for idx, scenario in enumerate(schedule, start=1):
        yield generate_conversation_record(idx, scenario, rng)


def write_dataset_jsonl(
    output_path: str | Path,
    count: int = 100_000,
    seed: int = 20261205,
) -> dict:
    """Generate dataset and stream it directly to JSONL, returning composition counts."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    scenario_counts: Counter[str] = Counter()
    outcome_counts: Counter[str] = Counter()
    difficulty_counts: Counter[str] = Counter()

    with path.open("w", encoding="utf-8") as fh:
        for record in generate_dataset(count=count, seed=seed):
            gt = record["ground_truth"]
            scenario_counts[gt["scenario_type"]] += 1
            outcome_counts[gt["expected_overall_outcome"]] += 1
            difficulty_counts[gt["difficulty"]] += 1
            fh.write(json.dumps(record, separators=(",", ":")) + "\n")

    return {
        "path": str(path),
        "count": count,
        "seed": seed,
        "scenario_counts": dict(scenario_counts),
        "expected_outcome_counts": dict(outcome_counts),
        "difficulty_counts": dict(difficulty_counts),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate reproducible synthetic voice-call benchmark dataset."
    )
    parser.add_argument("--count", type=int, default=100_000, help="Number of records to generate.")
    parser.add_argument("--seed", type=int, default=20261205, help="Deterministic PRNG seed.")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parent / "data" / "conversations_100k.jsonl",
        help="Destination JSONL path.",
    )
    args = parser.parse_args()
    summary = write_dataset_jsonl(args.output, count=args.count, seed=args.seed)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
