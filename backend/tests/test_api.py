"""API endpoint tests covering health, submit, get, list, validation, and idempotency."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _sample_payload(conversation_id: str = "conv-api-001", text: str | None = None) -> dict:
    return {
        "conversation_id": conversation_id,
        "metadata": {
            "agent_id": "AGT-2048",
            "agent_name": "S. Takahashi",
            "queue": "Wealth Advisory",
            "channel": "outbound_voice",
            "product_type": "variable_income_fund",
            "pre_authenticated_ivr": False,
        },
        "turns": [
            {
                "turn_id": "t1",
                "speaker": "agent",
                "timestamp": "00:05",
                "text": text
                or "This product delivers a guaranteed return of 8% and is completely risk-free.",
            }
        ],
    }


def test_health_and_policies_endpoints(client: TestClient) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["database_ok"] is True
    assert body["policies_loaded"] == 5
    assert "not a certified" in body["compliance_disclaimer"].lower()

    policies = client.get("/api/v1/policies")
    assert policies.status_code == 200
    pol_body = policies.json()
    assert len(pol_body["policies"]) == 5


def test_submit_retrieve_and_list_audit_records(client: TestClient) -> None:
    create_resp = client.post("/api/v1/audits", json=_sample_payload("conv-api-101"))
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["conversation_id"] == "conv-api-101"
    assert created["idempotent_replay"] is False
    assert created["overall_outcome"] == "violation_detected"
    assert "does not prove safety" in created["compliance_disclaimer"].lower()

    audit_id = created["audit_id"]
    get_resp = client.get(f"/api/v1/audits/{audit_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["audit_id"] == audit_id

    list_resp = client.get("/api/v1/audits?outcome=violation_detected&queue=Wealth%20Advisory")
    assert list_resp.status_code == 200
    list_body = list_resp.json()
    assert list_body["total"] == 1
    assert list_body["items"][0]["audit_id"] == audit_id


def test_idempotency_replay_and_conflict(client: TestClient) -> None:
    payload = _sample_payload("conv-idem-001")

    first = client.post("/api/v1/audits", json=payload)
    assert first.status_code == 201
    first_data = first.json()
    assert first_data["idempotent_replay"] is False

    # Identical retry returns 200 with idempotent_replay=True and no duplicate DB row
    replay = client.post("/api/v1/audits", json=payload)
    assert replay.status_code == 200
    replay_data = replay.json()
    assert replay_data["idempotent_replay"] is True
    assert replay_data["audit_id"] == first_data["audit_id"]

    listing = client.get("/api/v1/audits")
    assert listing.status_code == 200
    assert listing.json()["total"] == 1

    # Different payload reusing same conversation_id -> 409 Conflict
    modified = _sample_payload("conv-idem-001", text="Everything looks good today.")
    conflict = client.post("/api/v1/audits", json=modified)
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "CONVERSATION_ID_CONFLICT"


def test_get_missing_audit_returns_404(client: TestClient) -> None:
    resp = client.get("/api/v1/audits/aud_does_not_exist")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"


def test_malformed_inputs_return_structured_422_without_echoing_pii(client: TestClient) -> None:
    # Missing conversation_id, invalid speaker, invalid timestamp, extra unknown field
    bad_payload = {
        "metadata": {"agent_id": "AGT-1", "unexpected_field": "secret"},
        "turns": [
            {
                "turn_id": "t1",
                "speaker": "bot_unknown",
                "timestamp": "99:99",
                "text": "Sensitive SSN 123-45-6789 should not appear in error output.",
            }
        ],
    }
    resp = client.post("/api/v1/audits", json=bad_payload)
    assert resp.status_code == 422
    body = resp.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert "123-45-6789" not in resp.text

    # Empty turns list -> 422
    empty_turns = _sample_payload("conv-empty-turns")
    empty_turns["turns"] = []
    resp_empty = client.post("/api/v1/audits", json=empty_turns)
    assert resp_empty.status_code == 422
    assert resp_empty.json()["error"]["code"] == "VALIDATION_ERROR"

    # Invalid JSON syntax -> 422 structured error
    resp_json = client.post(
        "/api/v1/audits",
        content="{broken json",
        headers={"Content-Type": "application/json"},
    )
    assert resp_json.status_code == 422
    assert resp_json.json()["error"]["code"] == "VALIDATION_ERROR"


def test_list_pagination_and_conversation_id_filter(client: TestClient) -> None:
    for idx in range(3):
        resp = client.post("/api/v1/audits", json=_sample_payload(f"conv-page-{idx}"))
        assert resp.status_code == 201

    page_one = client.get("/api/v1/audits?limit=2&offset=0")
    assert page_one.status_code == 200
    assert page_one.json()["total"] == 3
    assert len(page_one.json()["items"]) == 2

    filtered = client.get("/api/v1/audits?conversation_id=conv-page-1")
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["conversation_id"] == "conv-page-1"


def test_metrics_endpoint_aggregates_all_persisted_audits(client: TestClient) -> None:
    empty_metrics = client.get("/api/v1/metrics")
    assert empty_metrics.status_code == 200
    assert empty_metrics.json()["total_audits"] == 0
    assert empty_metrics.json()["avg_latency_ms"] is None

    # 1 violation_detected, 1 no_violation_detected, 1 indeterminate
    assert client.post("/api/v1/audits", json=_sample_payload("conv-m-1")).status_code == 201
    assert (
        client.post(
            "/api/v1/audits",
            json={
                "conversation_id": "conv-m-2",
                "metadata": {"agent_id": "AGT-2", "queue": "Onboarding", "pre_authenticated_ivr": True},
                "turns": [
                    {
                        "turn_id": "t1",
                        "speaker": "agent",
                        "timestamp": "00:05",
                        "text": "Welcome! Let me review your onboarding fee terms.",
                    }
                ],
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/audits",
            json={
                "conversation_id": "conv-m-3",
                "metadata": {"agent_id": "AGT-3", "queue": "Billing"},
                "turns": [
                    {
                        "turn_id": "t1",
                        "speaker": "agent",
                        "timestamp": "00:05",
                        "text": "Hello [inaudible] regarding your account.",
                    }
                ],
            },
        ).status_code
        == 201
    )

    metrics = client.get("/api/v1/metrics")
    assert metrics.status_code == 200
    body = metrics.json()
    assert body["total_audits"] == 3
    assert body["violation_detected_count"] == 1
    assert body["no_violation_detected_count"] == 1
    assert body["indeterminate_count"] == 1
    assert body["critical_audits_count"] == 1
    assert body["avg_latency_ms"] is not None
    assert len(body["daily_volume"]) == 1
    assert len(body["rule_breakdown"]) == 5


