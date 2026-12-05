"""Tests for database failure resilience and log-hygiene guarantees."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import DEFAULT_POLICIES_PATH, Settings
from app.db import DatabasePersistenceError
from app.main import create_app


def test_database_failure_returns_structured_503(
    client: TestClient, monkeypatch: object
) -> None:
    def _broken_connect(*_args: object, **_kwargs: object) -> object:
        raise DatabasePersistenceError("Simulated SQLite outage")

    repo = client.app.state.repository
    monkeypatch.setattr(repo, "_connect", _broken_connect)

    health = client.get("/health")
    assert health.status_code == 503
    assert health.json()["status"] == "degraded"
    assert health.json()["database_ok"] is False

    list_resp = client.get("/api/v1/audits")
    assert list_resp.status_code == 503
    assert list_resp.json()["error"]["code"] == "DATABASE_UNAVAILABLE"

    submit_resp = client.post(
        "/api/v1/audits",
        json={
            "conversation_id": "conv-db-fail",
            "metadata": {"agent_id": "AGT-99"},
            "turns": [
                {
                    "turn_id": "t1",
                    "speaker": "agent",
                    "timestamp": "00:05",
                    "text": "Standard greeting.",
                }
            ],
        },
    )
    assert submit_resp.status_code == 503
    assert submit_resp.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_application_logs_never_contain_raw_transcripts_or_pii(
    tmp_path: Path, caplog: object
) -> None:
    secret_pan = "4111 1111 1111 1111"
    secret_ssn = "987-65-4321"
    secret_phrase = "CONFIDENTIAL_CUSTOMER_PHRASE_XYZ"

    settings = Settings(
        database_path=str(tmp_path / "log_test.db"),
        policies_path=str(DEFAULT_POLICIES_PATH),
    )
    app = create_app(settings=settings)

    with caplog.at_level(logging.DEBUG):
        with TestClient(app) as local_client:
            resp = local_client.post(
                "/api/v1/audits",
                json={
                    "conversation_id": "conv-log-hygiene-01",
                    "metadata": {"agent_id": "AGT-77", "queue": "Billing"},
                    "turns": [
                        {
                            "turn_id": "t1",
                            "speaker": "agent",
                            "timestamp": "00:10",
                            "text": f"{secret_phrase} card {secret_pan} ssn {secret_ssn}",
                        }
                    ],
                },
            )
            assert resp.status_code == 201
            audit_id = resp.json()["audit_id"]
            local_client.get(f"/api/v1/audits/{audit_id}")
            local_client.get("/api/v1/audits")

    log_output = caplog.text
    assert "audit_completed" in log_output
    assert "conv-log-hygiene-01" in log_output
    assert secret_pan not in log_output
    assert secret_ssn not in log_output
    assert secret_phrase not in log_output
