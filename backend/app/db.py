"""SQLite persistence layer with idempotency and structured database error handling."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from app.config import PROTOTYPE_DISCLAIMER
from app.engine.verifier import VerificationOutput
from app.schemas import (
    AuditListItem,
    AuditMetricsResponse,
    AuditRecordResponse,
    AuditSubmitRequest,
    DailyVolumeMetric,
    OverallAuditOutcome,
    RuleDetectionMetric,
)


class DatabasePersistenceError(RuntimeError):
    """Raised when SQLite storage cannot be reached or fails an operation."""


class IdempotencyConflictError(RuntimeError):
    """Raised when a conversation_id is reused with a different request payload."""


def compute_payload_hash(request: AuditSubmitRequest) -> str:
    """Compute a deterministic SHA-256 hash of the canonical request payload."""
    canonical = json.dumps(
        request.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class AuditRepository:
    """SQLite repository managing audit records and idempotent submissions."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(self.db_path), timeout=5.0)
            conn.row_factory = sqlite3.Row
        except (sqlite3.Error, OSError) as exc:
            raise DatabasePersistenceError(f"Unable to open database: {exc}") from exc
        try:
            yield conn
            conn.commit()
        except sqlite3.Error as exc:
            conn.rollback()
            raise DatabasePersistenceError(f"Database transaction failed: {exc}") from exc
        finally:
            conn.close()

    def init_schema(self) -> None:
        """Create required SQLite tables and indexes if they do not exist."""
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audits (
                    audit_id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL UNIQUE,
                    payload_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    overall_outcome TEXT NOT NULL,
                    detected_count INTEGER NOT NULL,
                    indeterminate_count INTEGER NOT NULL,
                    highest_severity_detected TEXT,
                    queue TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    latency_ms REAL NOT NULL,
                    policy_version TEXT NOT NULL,
                    result_json TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_audits_created_at ON audits(created_at DESC)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_audits_outcome ON audits(overall_outcome)"
            )

    def check_health(self) -> bool:
        """Verify SQLite database read/write readiness."""
        try:
            with self._connect() as conn:
                conn.execute("SELECT 1").fetchone()
            return True
        except DatabasePersistenceError:
            return False

    def create_or_get_idempotent(
        self,
        request: AuditSubmitRequest,
        verification: VerificationOutput,
        policy_version: str,
    ) -> AuditRecordResponse:
        """Persist a new audit or replay an existing record for the same conversation_id."""
        payload_hash = compute_payload_hash(request)
        existing = self._get_by_conversation_id(request.conversation_id)
        if existing is not None:
            stored_hash, stored_record = existing
            if stored_hash != payload_hash:
                raise IdempotencyConflictError(
                    f"conversation_id '{request.conversation_id}' already exists with a different payload."
                )
            return stored_record.model_copy(update={"idempotent_replay": True})

        audit_id = f"aud_{uuid.uuid4().hex[:16]}"
        created_at = datetime.now(timezone.utc).isoformat()
        record = AuditRecordResponse(
            audit_id=audit_id,
            conversation_id=request.conversation_id,
            created_at=created_at,
            idempotent_replay=False,
            overall_outcome=verification.overall_outcome,
            summary=verification.summary,
            rule_results=verification.rule_results,
            latency_ms=verification.latency_ms,
            metadata=request.metadata,
            policy_version=policy_version,
            assessment_note=verification.assessment_note,
            compliance_disclaimer=PROTOTYPE_DISCLAIMER,
        )
        serialized = record.model_dump_json()

        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO audits (
                        audit_id,
                        conversation_id,
                        payload_hash,
                        created_at,
                        overall_outcome,
                        detected_count,
                        indeterminate_count,
                        highest_severity_detected,
                        queue,
                        agent_id,
                        latency_ms,
                        policy_version,
                        result_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        record.audit_id,
                        record.conversation_id,
                        payload_hash,
                        record.created_at,
                        record.overall_outcome,
                        record.summary.detected_count,
                        record.summary.indeterminate_count,
                        record.summary.highest_severity_detected,
                        record.metadata.queue,
                        record.metadata.agent_id,
                        record.latency_ms,
                        record.policy_version,
                        serialized,
                    ),
                )
            return record
        except DatabasePersistenceError as exc:
            # Handle concurrent UNIQUE constraint race by checking existing record
            if "UNIQUE constraint failed" in str(exc):
                raced = self._get_by_conversation_id(request.conversation_id)
                if raced is not None:
                    stored_hash, stored_record = raced
                    if stored_hash != payload_hash:
                        raise IdempotencyConflictError(
                            f"conversation_id '{request.conversation_id}' already exists with a different payload."
                        ) from exc
                    return stored_record.model_copy(update={"idempotent_replay": True})
            raise

    def _get_by_conversation_id(
        self, conversation_id: str
    ) -> tuple[str, AuditRecordResponse] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_hash, result_json FROM audits WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchone()
        if row is None:
            return None
        record = AuditRecordResponse.model_validate_json(row["result_json"])
        return row["payload_hash"], record

    def get_by_audit_id(self, audit_id: str) -> AuditRecordResponse | None:
        """Retrieve a stored audit record by its audit_id."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT result_json FROM audits WHERE audit_id = ?",
                (audit_id,),
            ).fetchone()
        if row is None:
            return None
        return AuditRecordResponse.model_validate_json(row["result_json"])

    def list_audits(
        self,
        *,
        limit: int = 25,
        offset: int = 0,
        outcome: OverallAuditOutcome | None = None,
        queue: str | None = None,
        conversation_id: str | None = None,
    ) -> tuple[list[AuditListItem], int]:
        """List stored audit summaries with optional filtering and pagination."""
        clauses: list[str] = []
        params: list[object] = []

        if outcome is not None:
            clauses.append("overall_outcome = ?")
            params.append(outcome)
        if queue is not None:
            clauses.append("queue = ?")
            params.append(queue)
        if conversation_id is not None:
            clauses.append("conversation_id = ?")
            params.append(conversation_id)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        with self._connect() as conn:
            total_row = conn.execute(
                f"SELECT COUNT(*) AS cnt FROM audits {where_sql}",
                params,
            ).fetchone()
            total = int(total_row["cnt"]) if total_row is not None else 0

            rows = conn.execute(
                f"""
                SELECT
                    audit_id,
                    conversation_id,
                    created_at,
                    overall_outcome,
                    detected_count,
                    indeterminate_count,
                    highest_severity_detected,
                    queue,
                    agent_id,
                    latency_ms
                FROM audits
                {where_sql}
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                [*params, limit, offset],
            ).fetchall()

        items = [
            AuditListItem(
                audit_id=row["audit_id"],
                conversation_id=row["conversation_id"],
                created_at=row["created_at"],
                overall_outcome=row["overall_outcome"],
                detected_count=int(row["detected_count"]),
                indeterminate_count=int(row["indeterminate_count"]),
                highest_severity_detected=row["highest_severity_detected"],
                queue=row["queue"],
                agent_id=row["agent_id"],
                latency_ms=float(row["latency_ms"]),
            )
            for row in rows
        ]
        return items, total

    def get_metrics(self) -> AuditMetricsResponse:
        """Compute exact aggregate metrics across all persisted audit records."""
        with self._connect() as conn:
            summary_row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_audits,
                    SUM(CASE WHEN overall_outcome = 'no_violation_detected' THEN 1 ELSE 0 END) AS no_violation_cnt,
                    SUM(CASE WHEN overall_outcome = 'violation_detected' THEN 1 ELSE 0 END) AS violation_cnt,
                    SUM(CASE WHEN overall_outcome = 'indeterminate' THEN 1 ELSE 0 END) AS indeterminate_cnt,
                    SUM(CASE WHEN highest_severity_detected = 'critical' THEN 1 ELSE 0 END) AS critical_cnt,
                    AVG(latency_ms) AS avg_latency
                FROM audits
                """
            ).fetchone()

            latency_rows = conn.execute(
                "SELECT latency_ms FROM audits ORDER BY latency_ms ASC"
            ).fetchall()

            daily_rows = conn.execute(
                """
                SELECT
                    substr(created_at, 1, 10) AS day,
                    SUM(CASE WHEN overall_outcome = 'no_violation_detected' THEN 1 ELSE 0 END) AS no_violation_cnt,
                    SUM(CASE WHEN overall_outcome = 'violation_detected' THEN 1 ELSE 0 END) AS violation_cnt,
                    SUM(CASE WHEN overall_outcome = 'indeterminate' THEN 1 ELSE 0 END) AS indeterminate_cnt
                FROM audits
                GROUP BY substr(created_at, 1, 10)
                ORDER BY day DESC
                LIMIT 7
                """
            ).fetchall()

            result_rows = conn.execute("SELECT result_json FROM audits").fetchall()

        total_audits = int(summary_row["total_audits"] or 0) if summary_row else 0
        no_violation_cnt = int(summary_row["no_violation_cnt"] or 0) if summary_row else 0
        violation_cnt = int(summary_row["violation_cnt"] or 0) if summary_row else 0
        indeterminate_cnt = int(summary_row["indeterminate_cnt"] or 0) if summary_row else 0
        critical_cnt = int(summary_row["critical_cnt"] or 0) if summary_row else 0
        avg_latency = (
            round(float(summary_row["avg_latency"]), 3)
            if summary_row and summary_row["avg_latency"] is not None
            else None
        )

        p95_latency: float | None = None
        if latency_rows:
            latencies = [float(r["latency_ms"]) for r in latency_rows]
            idx = min(len(latencies) - 1, max(0, int(0.95 * (len(latencies) - 1))))
            p95_latency = round(latencies[idx], 3)

        daily_volume = [
            DailyVolumeMetric(
                date=row["day"],
                no_violation_detected=int(row["no_violation_cnt"] or 0),
                violation_detected=int(row["violation_cnt"] or 0),
                indeterminate=int(row["indeterminate_cnt"] or 0),
            )
            for row in reversed(daily_rows)
        ]

        rule_agg: dict[str, dict[str, object]] = {}
        for row in result_rows:
            record = AuditRecordResponse.model_validate_json(row["result_json"])
            for rr in record.rule_results:
                entry = rule_agg.setdefault(
                    rr.rule_id,
                    {
                        "rule_id": rr.rule_id,
                        "rule_name": rr.rule_name,
                        "category": rr.category,
                        "detected_count": 0,
                        "indeterminate_count": 0,
                    },
                )
                if rr.outcome == "detected":
                    entry["detected_count"] = int(entry["detected_count"]) + 1
                elif rr.outcome == "indeterminate":
                    entry["indeterminate_count"] = int(entry["indeterminate_count"]) + 1

        rule_breakdown = sorted(
            (
                RuleDetectionMetric(
                    rule_id=str(v["rule_id"]),
                    rule_name=str(v["rule_name"]),
                    category=str(v["category"]),
                    detected_count=int(v["detected_count"]),
                    indeterminate_count=int(v["indeterminate_count"]),
                )
                for v in rule_agg.values()
            ),
            key=lambda item: (-item.detected_count, -item.indeterminate_count, item.rule_id),
        )

        return AuditMetricsResponse(
            total_audits=total_audits,
            no_violation_detected_count=no_violation_cnt,
            violation_detected_count=violation_cnt,
            indeterminate_count=indeterminate_cnt,
            critical_audits_count=critical_cnt,
            avg_latency_ms=avg_latency,
            p95_latency_ms=p95_latency,
            daily_volume=daily_volume,
            rule_breakdown=rule_breakdown,
            compliance_disclaimer=PROTOTYPE_DISCLAIMER,
        )
