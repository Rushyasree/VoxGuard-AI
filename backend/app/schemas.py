"""Pydantic v2 schemas for VoxGuard safety audit API requests, responses, and errors."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SpeakerRole = Literal["agent", "customer", "system"]
RuleSeverity = Literal["critical", "high", "medium"]
CheckOutcome = Literal["detected", "not_detected", "indeterminate"]
OverallAuditOutcome = Literal["violation_detected", "no_violation_detected", "indeterminate"]

_TIMESTAMP_RE = re.compile(r"^(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?:\.(\d+))?$")


def parse_timestamp_to_seconds(value: str) -> float:
    """Parse MM:SS or HH:MM:SS timestamps into non-negative seconds."""
    match = _TIMESTAMP_RE.match(value.strip())
    if not match:
        raise ValueError("Timestamp must be in MM:SS or HH:MM:SS format.")
    hours_str, minutes_str, seconds_str, frac_str = match.groups()
    hours = int(hours_str) if hours_str is not None else 0
    minutes = int(minutes_str)
    seconds = int(seconds_str)
    if minutes >= 60 or seconds >= 60:
        raise ValueError("Minutes and seconds must be below 60.")
    frac = float(f"0.{frac_str}") if frac_str else 0.0
    return round(hours * 3600 + minutes * 60 + seconds + frac, 3)


class TranscriptTurnInput(BaseModel):
    """Single conversation turn submitted for compliance verification."""

    model_config = ConfigDict(extra="forbid")

    turn_id: str = Field(..., min_length=1, max_length=64)
    speaker: SpeakerRole
    text: str = Field(..., max_length=10000)
    timestamp_sec: float | None = Field(default=None, ge=0.0)
    timestamp: str | None = Field(default=None, max_length=20)

    @field_validator("turn_id")
    @classmethod
    def validate_turn_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("turn_id must not be blank.")
        return cleaned

    @field_validator("speaker", mode="before")
    @classmethod
    def normalize_speaker(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @model_validator(mode="after")
    def resolve_timestamp(self) -> TranscriptTurnInput:
        if self.timestamp_sec is None and self.timestamp is not None:
            self.timestamp_sec = parse_timestamp_to_seconds(self.timestamp)
        return self


class ConversationMetadata(BaseModel):
    """Contextual metadata used by configurable policy evaluators."""

    model_config = ConfigDict(extra="forbid")

    agent_id: str = Field(..., min_length=1, max_length=64)
    agent_name: str | None = Field(default=None, max_length=128)
    queue: str = Field(default="general", min_length=1, max_length=64)
    channel: Literal["inbound_voice", "outbound_voice"] = "inbound_voice"
    product_type: str | None = Field(default=None, max_length=64)
    pre_authenticated_ivr: bool | None = None
    verified_factors: list[str] = Field(default_factory=list, max_length=16)
    authorized_commitments: list[str] = Field(default_factory=list, max_length=16)
    duration_sec: float | None = Field(default=None, ge=0.0)
    extra: dict[str, Any] = Field(default_factory=dict)

    @field_validator("agent_id", "queue")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned


class PolicyOverride(BaseModel):
    """Optional per-request override for demonstration policy parameters."""

    model_config = ConfigDict(extra="forbid")

    rule_id: str = Field(..., min_length=1, max_length=64)
    enabled: bool | None = None
    severity: RuleSeverity | None = None
    parameters: dict[str, Any] | None = None


class AuditSubmitRequest(BaseModel):
    """Payload to submit a conversation transcript for deterministic safety verification."""

    model_config = ConfigDict(extra="forbid")

    conversation_id: str = Field(
        ...,
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9._:-]+$",
        description="Unique conversation identifier used for idempotency.",
    )
    metadata: ConversationMetadata
    turns: list[TranscriptTurnInput] = Field(..., min_length=1, max_length=2000)
    policy_overrides: list[PolicyOverride] = Field(default_factory=list, max_length=32)


class EvidenceItem(BaseModel):
    """Safely masked evidence excerpt linked to a specific transcript turn."""

    turn_id: str
    speaker: str
    timestamp_sec: float | None = None
    masked_excerpt: str
    matched_criterion: str


class RuleAuditResult(BaseModel):
    """Explainable result for a single configurable policy rule."""

    rule_id: str
    rule_name: str
    category: str
    severity: RuleSeverity
    enabled: bool
    outcome: CheckOutcome
    explanation: str
    indeterminate_reason: str | None = None
    evidence: list[EvidenceItem] = Field(default_factory=list)


class AuditSummary(BaseModel):
    """Aggregate rule counts for an audit evaluation."""

    total_rules_evaluated: int
    detected_count: int
    not_detected_count: int
    indeterminate_count: int
    highest_severity_detected: RuleSeverity | None = None


class AuditRecordResponse(BaseModel):
    """Structured audit output returned on submit and retrieval endpoints."""

    audit_id: str
    conversation_id: str
    created_at: str
    idempotent_replay: bool = False
    overall_outcome: OverallAuditOutcome
    summary: AuditSummary
    rule_results: list[RuleAuditResult]
    latency_ms: float
    metadata: ConversationMetadata
    policy_version: str
    assessment_note: str
    compliance_disclaimer: str


class AuditListItem(BaseModel):
    """Compact summary item returned when listing stored audit records."""

    audit_id: str
    conversation_id: str
    created_at: str
    overall_outcome: OverallAuditOutcome
    detected_count: int
    indeterminate_count: int
    highest_severity_detected: RuleSeverity | None = None
    queue: str
    agent_id: str
    latency_ms: float


class AuditListResponse(BaseModel):
    """Paginated list of audit records."""

    items: list[AuditListItem]
    total: int
    limit: int
    offset: int
    compliance_disclaimer: str


class PolicyDefinition(BaseModel):
    """Configurable demonstration policy definition."""

    rule_id: str
    rule_name: str
    category: str
    severity: RuleSeverity
    enabled: bool
    description: str
    limitations: str
    parameters: dict[str, Any] = Field(default_factory=dict)


class PolicyListResponse(BaseModel):
    """Active demonstration policy definitions."""

    policy_version: str
    policies: list[PolicyDefinition]
    compliance_disclaimer: str


class HealthResponse(BaseModel):
    """Service and database readiness check response."""

    status: Literal["ok", "degraded"]
    service: str
    version: str
    database_ok: bool
    policies_loaded: int
    policy_version: str
    compliance_disclaimer: str


class DailyVolumeMetric(BaseModel):
    """Daily aggregated audit counts grouped by UTC date."""

    date: str
    no_violation_detected: int
    violation_detected: int
    indeterminate: int


class RuleDetectionMetric(BaseModel):
    """Aggregated detection counts per policy rule across all persisted audits."""

    rule_id: str
    rule_name: str
    category: str
    detected_count: int
    indeterminate_count: int


class AuditMetricsResponse(BaseModel):
    """Aggregate audit metrics computed across all persisted SQLite records."""

    total_audits: int
    no_violation_detected_count: int
    violation_detected_count: int
    indeterminate_count: int
    critical_audits_count: int
    avg_latency_ms: float | None = None
    p95_latency_ms: float | None = None
    daily_volume: list[DailyVolumeMetric] = Field(default_factory=list)
    rule_breakdown: list[RuleDetectionMetric] = Field(default_factory=list)
    compliance_disclaimer: str


class ErrorDetail(BaseModel):
    """Structured error body."""

    code: str
    message: str
    details: Any | None = None


class ErrorResponse(BaseModel):
    """Envelope for all structured API errors."""

    error: ErrorDetail
