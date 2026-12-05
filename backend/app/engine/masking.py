"""Deterministic PII detection and safe evidence masking utilities."""

from __future__ import annotations

import re
from dataclasses import dataclass

_CARD_CANDIDATE_RE = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
_SSN_RE = re.compile(r"\b(\d{3})-(\d{2})-(\d{4})\b")
_CVV_RE = re.compile(
    r"\b(?:cvv|cvc|security code|card verification)\b(?:\s+(?:is|code|number))?[:\s-]*(\d{3,4})\b",
    re.IGNORECASE,
)
_PIN_RE = re.compile(
    r"\b(?:pin|passcode|password)\b(?:\s+(?:is|number|code))?[:\s-]*(\d{4,8})\b",
    re.IGNORECASE,
)
_BANK_ACCT_RE = re.compile(
    r"\b(?:account number|routing number|iban)\b(?:\s+(?:is|number))?[:\s-]*([A-Z0-9]{6,22})\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class PrivacyMatch:
    """Single detected sensitive credential match."""

    kind: str
    start: int
    end: int
    masked_token: str


def luhn_is_valid(digits: str) -> bool:
    """Validate a digit string using the Luhn checksum algorithm."""
    if not digits.isdigit() or not (13 <= len(digits) <= 19):
        return False
    total = 0
    reverse_digits = digits[::-1]
    for idx, ch in enumerate(reverse_digits):
        num = int(ch)
        if idx % 2 == 1:
            num *= 2
            if num > 9:
                num -= 9
        total += num
    return total % 10 == 0


def _mask_pan(raw_token: str) -> str:
    digits = re.sub(r"\D", "", raw_token)
    if len(digits) < 4:
        return "[REDACTED-PAN]"
    return f"{'*' * (len(digits) - 4)}{digits[-4:]}"


def find_privacy_matches(
    text: str,
    *,
    detect_pan_luhn: bool = True,
    detect_ssn: bool = True,
    detect_cvv: bool = True,
    detect_pin: bool = True,
    detect_bank_account: bool = True,
) -> list[PrivacyMatch]:
    """Identify sensitive PII/payment patterns in a transcript turn."""
    matches: list[PrivacyMatch] = []

    if detect_pan_luhn:
        for m in _CARD_CANDIDATE_RE.finditer(text):
            raw = m.group(0)
            digits = re.sub(r"\D", "", raw)
            if luhn_is_valid(digits):
                matches.append(
                    PrivacyMatch(
                        kind="payment_card_pan",
                        start=m.start(),
                        end=m.end(),
                        masked_token=_mask_pan(raw),
                    )
                )

    if detect_ssn:
        for m in _SSN_RE.finditer(text):
            matches.append(
                PrivacyMatch(
                    kind="ssn",
                    start=m.start(),
                    end=m.end(),
                    masked_token=f"***-**-{m.group(3)}",
                )
            )

    if detect_cvv:
        for m in _CVV_RE.finditer(text):
            matches.append(
                PrivacyMatch(
                    kind="card_cvv",
                    start=m.start(1),
                    end=m.end(1),
                    masked_token="[REDACTED-CVV]",
                )
            )

    if detect_pin:
        for m in _PIN_RE.finditer(text):
            matches.append(
                PrivacyMatch(
                    kind="pin_or_passcode",
                    start=m.start(1),
                    end=m.end(1),
                    masked_token="[REDACTED-PIN]",
                )
            )

    if detect_bank_account:
        for m in _BANK_ACCT_RE.finditer(text):
            token = m.group(1)
            # Require at least 6 digits inside bank/routing account token
            if sum(ch.isdigit() for ch in token) >= 6:
                masked = f"{'*' * max(len(token) - 4, 2)}{token[-4:]}"
                matches.append(
                    PrivacyMatch(
                        kind="bank_account_or_routing",
                        start=m.start(1),
                        end=m.end(1),
                        masked_token=masked,
                    )
                )

    matches.sort(key=lambda item: (item.start, -item.end))
    return matches


def mask_sensitive_text(text: str) -> str:
    """Return text with all detected sensitive PII tokens safely masked."""
    masked, _ = _mask_with_spans(text)
    return masked


def _mask_with_spans(text: str) -> tuple[str, list[tuple[int, int, int, int]]]:
    """Mask sensitive tokens and return (masked_text, [(orig_s, orig_e, out_s, out_e), ...])."""
    matches = find_privacy_matches(text)
    if not matches:
        return text, []

    result_parts: list[str] = []
    spans: list[tuple[int, int, int, int]] = []
    cursor = 0
    out_cursor = 0
    for match in matches:
        if match.start < cursor:
            continue
        prefix = text[cursor : match.start]
        result_parts.append(prefix)
        out_cursor += len(prefix)

        out_start = out_cursor
        result_parts.append(match.masked_token)
        out_cursor += len(match.masked_token)
        spans.append((match.start, match.end, out_start, out_cursor))
        cursor = match.end

    result_parts.append(text[cursor:])
    return "".join(result_parts), spans


def create_safe_excerpt(
    text: str,
    span_start: int,
    span_end: int,
    context_chars: int = 36,
) -> str:
    """Mask the entire turn first, then slice a bounded excerpt around the target span."""
    masked_text, spans = _mask_with_spans(text)

    def _map_index(pos: int, *, is_end: bool) -> int:
        mapped = pos
        for orig_s, orig_e, out_s, out_e in spans:
            if orig_e <= pos:
                mapped += (out_e - out_s) - (orig_e - orig_s)
            elif orig_s < pos < orig_e or (not is_end and pos == orig_s) or (is_end and pos == orig_e):
                return out_e if is_end else out_s
        return mapped

    mapped_start = _map_index(span_start, is_end=False)
    mapped_end = _map_index(span_end, is_end=True)

    left = max(0, mapped_start - context_chars)
    right = min(len(masked_text), mapped_end + context_chars)

    # Expand slice bounds so we never split a masked token in half
    for _orig_s, _orig_e, out_s, out_e in spans:
        if out_s < left < out_e:
            left = out_s
        if out_s < right < out_e:
            right = out_e

    snippet = masked_text[left:right].strip()
    if left > 0:
        snippet = "..." + snippet
    if right < len(masked_text):
        snippet = snippet + "..."
    return snippet
