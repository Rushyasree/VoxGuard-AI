"""Safe structured logging utilities that never emit raw transcripts or PII."""

import logging
import re
from typing import Any

LOGGER_NAME = "voxguard.backend"

_ALLOWED_LOG_KEYS = frozenset(
    {
        "event",
        "audit_id",
        "conversation_id",
        "outcome",
        "latency_ms",
        "idempotent_replay",
        "status_code",
        "error_code",
        "rule_count",
        "limit",
        "offset",
    }
)


def get_logger() -> logging.Logger:
    """Return the configured VoxGuard backend logger."""
    logger = logging.getLogger(LOGGER_NAME)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            fmt="%(asctime)s %(levelname)s [%(name)s] %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%SZ",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = True
    return logger


def sanitize_log_value(value: Any) -> str:
    """Coerce scalar log fields safely while stripping newlines/control chars."""
    text = str(value)
    return re.sub(r"[\r\n\t]+", " ", text)[:128]


def log_audit_event(logger: logging.Logger, level: int, **fields: Any) -> None:
    """Emit a safe key-value log entry restricted to non-sensitive metadata fields."""
    safe_parts = []
    for key, value in fields.items():
        if key not in _ALLOWED_LOG_KEYS or value is None:
            continue
        safe_parts.append(f"{key}={sanitize_log_value(value)}")
    logger.log(level, " ".join(safe_parts))
