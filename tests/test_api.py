"""FastAPI endpoint tests with role-based access control."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from clinical_lab.api import create_app


@pytest.fixture()
def client(tmp_path) -> TestClient:
    app = create_app(database_path=str(tmp_path / "api.db"))
    return TestClient(app)


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_tools(client):
    response = client.get("/tools")
    body = response.json()
    assert "get_patient" in body["read"]
    assert "schedule_appointment" in body["write"]


def test_call_read_tool(client):
    response = client.post(
        "/tools/call",
        json={
            "tool": "get_patient",
            "payload": {"patient_id": "pat-000000"},
            "actor": "nurse-1",
            "role": "reader",
        },
    )
    assert response.status_code == 200
    assert response.json()["result"]["patient"]["id"] == "pat-000000"


def test_reader_write_blocked(client):
    future = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    response = client.post(
        "/tools/call",
        json={
            "tool": "schedule_appointment",
            "payload": {
                "patient_id": "pat-000000",
                "starts_at": future,
                "reason": "Follow-up",
                "idempotency_key": "api-key-000001",
            },
            "actor": "nurse-1",
            "role": "reader",
        },
    )
    assert response.status_code == 403


def test_invalid_payload_returns_422(client):
    response = client.post(
        "/tools/call",
        json={
            "tool": "get_patient",
            "payload": {"patient_id": "garbage"},
            "actor": "nurse-1",
            "role": "reader",
        },
    )
    assert response.status_code == 422


def test_unknown_tool_returns_404(client):
    response = client.post(
        "/tools/call",
        json={"tool": "nope", "payload": {}, "actor": "nurse-1", "role": "reader"},
    )
    assert response.status_code == 404


def test_audit_endpoint_reflects_calls(client):
    client.post(
        "/tools/call",
        json={
            "tool": "get_patient",
            "payload": {"patient_id": "pat-000000"},
            "actor": "nurse-1",
            "role": "reader",
        },
    )
    response = client.get("/audit")
    entries = response.json()["entries"]
    assert any(entry["action"] == "get_patient:read" for entry in entries)
