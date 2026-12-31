"""Typed tool validation, access control, and idempotency tests.

All data is synthetic; no real patient information is used.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from clinical_lab.seed import build_seed
from clinical_lab.store import Store
from clinical_lab.tools import (
    ToolContext,
    ToolError,
    call_tool,
)


@pytest.fixture()
def store(tmp_path) -> Store:
    store = Store(tmp_path / "test.db")
    data = build_seed(patients=3)
    for patient in data["patients"]:
        store.add_patient(patient)
    for observation in data["observations"]:
        store.add_observation(observation)
    for plan in data["care_plans"]:
        store.add_care_plan(plan)
    return store


@pytest.fixture()
def reader() -> ToolContext:
    return ToolContext(actor="nurse-1", role="reader")


@pytest.fixture()
def writer() -> ToolContext:
    return ToolContext(actor="coordinator-1", role="writer")


def test_get_patient_success(store, reader):
    result = call_tool("get_patient", store, reader, {"patient_id": "pat-000000"})
    assert result["patient"]["id"] == "pat-000000"


def test_get_patient_rejects_bad_id(store, reader):
    with pytest.raises(ToolError) as error:
        call_tool("get_patient", store, reader, {"patient_id": "not-a-patient"})
    assert error.value.code == "invalid_input"


def test_get_patient_missing(store, reader):
    with pytest.raises(ToolError) as error:
        call_tool("get_patient", store, reader, {"patient_id": "pat-999999"})
    assert error.value.code == "not_found"


def test_patient_scope_enforced(store, reader):
    scoped = ToolContext(
        actor="limited-1", role="reader", allowed_patient_ids=["pat-000001"]
    )
    with pytest.raises(ToolError) as error:
        call_tool("get_patient", store, scoped, {"patient_id": "pat-000000"})
    assert error.value.code == "forbidden"


def test_list_observations_returns_synthetic_results(store, reader):
    result = call_tool(
        "list_observations", store, reader, {"patient_id": "pat-000000", "limit": 5}
    )
    assert result["count"] <= 5
    for observation in result["observations"]:
        assert observation["patient_id"] == "pat-000000"


def test_list_observations_limit_bounds(store, reader):
    with pytest.raises(ToolError) as error:
        call_tool(
            "list_observations", store, reader,
            {"patient_id": "pat-000000", "limit": 0},
        )
    assert error.value.code == "invalid_input"


def test_writer_cannot_be_downgraded_for_read(store, writer):
    result = call_tool("get_patient", store, writer, {"patient_id": "pat-000000"})
    assert result["patient"]["id"] == "pat-000000"


def test_reader_cannot_write(store, reader):
    future = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    with pytest.raises(ToolError) as error:
        call_tool(
            "schedule_appointment", store, reader,
            {
                "patient_id": "pat-000000",
                "starts_at": future,
                "reason": "Follow-up",
                "idempotency_key": "key-00000001",
            },
        )
    assert error.value.code == "forbidden"


def test_schedule_appointment_requires_writer(store, writer):
    future = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    result = call_tool(
        "schedule_appointment", store, writer,
        {
            "patient_id": "pat-000000",
            "starts_at": future,
            "reason": "Follow-up",
            "idempotency_key": "key-00000002",
        },
    )
    assert result["idempotent_replay"] is False
    assert result["appointment"]["status"] == "booked"


def test_schedule_appointment_idempotent_replay(store, writer):
    future = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    payload = {
        "patient_id": "pat-000000",
        "starts_at": future,
        "reason": "Follow-up",
        "idempotency_key": "key-00000003",
    }
    first = call_tool("schedule_appointment", store, writer, payload)
    second = call_tool("schedule_appointment", store, writer, payload)
    assert first["appointment"]["id"] == second["appointment"]["id"]
    assert second["idempotent_replay"] is True


def test_schedule_appointment_rejects_past(store, writer):
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    with pytest.raises(ToolError) as error:
        call_tool(
            "schedule_appointment", store, writer,
            {
                "patient_id": "pat-000000",
                "starts_at": past,
                "reason": "Late",
                "idempotency_key": "key-00000004",
            },
        )
    assert error.value.code == "invalid_input"


def test_schedule_appointment_rejects_naive_timestamp(store, writer):
    with pytest.raises(ToolError) as error:
        call_tool(
            "schedule_appointment", store, writer,
            {
                "patient_id": "pat-000000",
                "starts_at": "2030-01-01T10:00:00",
                "reason": "Naive",
                "idempotency_key": "key-00000005",
            },
        )
    assert error.value.code == "invalid_input"


def test_get_guideline_success(store, reader):
    result = call_tool("get_guideline", store, reader, {"guideline_id": "cp-000001"})
    assert result["guideline"]["source"].startswith("Synthetic")


def test_unknown_tool(store, reader):
    with pytest.raises(ToolError) as error:
        call_tool("delete_everything", store, reader, {})
    assert error.value.code == "unknown_tool"


def test_audit_records_reads_and_writes(store, reader, writer):
    future = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    call_tool("get_patient", store, reader, {"patient_id": "pat-000000"})
    call_tool(
        "schedule_appointment", store, writer,
        {
            "patient_id": "pat-000000",
            "starts_at": future,
            "reason": "Follow-up",
            "idempotency_key": "key-00000006",
        },
    )
    entries = store.list_audit()
    actions = {entry["action"] for entry in entries}
    assert "get_patient:read" in actions
    assert "schedule_appointment:write" in actions


def test_seed_is_deterministic():
    first = build_seed(seed=42, patients=5)
    second = build_seed(seed=42, patients=5)
    assert [p.model_dump() for p in first["patients"]] == [
        p.model_dump() for p in second["patients"]
    ]
    assert [o.model_dump() for o in first["observations"]] == [
        o.model_dump() for o in second["observations"]
    ]
