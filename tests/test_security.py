"""W08 security tests: access control, approval gates, idempotency, concurrency.

Verifies the W08 acceptance criteria: zero unauthorized writes, zero duplicate
writes under concurrent requests, and read/write separation enforced.
"""

from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone

import pytest

from clinical_lab.seed import build_seed
from clinical_lab.store import Store
from clinical_lab.tools import ToolContext, ToolError, call_tool


@pytest.fixture()
def store(tmp_path) -> Store:
    store = Store(tmp_path / "sec.db")
    data = build_seed(patients=3)
    for patient in data["patients"]:
        store.add_patient(patient)
    for observation in data["observations"]:
        store.add_observation(observation)
    return store


def _future() -> str:
    return (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()


def test_reader_cannot_write_any_tool(store):
    reader = ToolContext(actor="nurse", role="reader")
    with pytest.raises(ToolError) as error:
        call_tool(
            "schedule_appointment",
            store,
            reader,
            {
                "patient_id": "pat-000000",
                "starts_at": _future(),
                "reason": "Follow-up",
                "idempotency_key": "sec-key-000001",
            },
        )
    assert error.value.code == "forbidden"


def test_scoped_reader_cannot_read_other_patients(store):
    scoped = ToolContext(
        actor="limited", role="reader", allowed_patient_ids=["pat-000001"]
    )
    with pytest.raises(ToolError) as error:
        call_tool(
            "get_patient", store, scoped, {"patient_id": "pat-000000"}
        )
    assert error.value.code == "forbidden"


def test_scoped_reader_can_read_allowed_patient(store):
    scoped = ToolContext(
        actor="limited", role="reader", allowed_patient_ids=["pat-000001"]
    )
    result = call_tool(
        "get_patient", store, scoped, {"patient_id": "pat-000001"}
    )
    assert result["patient"]["id"] == "pat-000001"


def test_writer_cannot_write_outside_scope(store):
    scoped_writer = ToolContext(
        actor="coord", role="writer", allowed_patient_ids=["pat-000002"]
    )
    with pytest.raises(ToolError) as error:
        call_tool(
            "schedule_appointment",
            store,
            scoped_writer,
            {
                "patient_id": "pat-000000",
                "starts_at": _future(),
                "reason": "Follow-up",
                "idempotency_key": "sec-key-000002",
            },
        )
    assert error.value.code == "forbidden"


def test_idempotency_key_prevents_duplicate_write(store):
    writer = ToolContext(actor="coord", role="writer")
    payload = {
        "patient_id": "pat-000000",
        "starts_at": _future(),
        "reason": "Follow-up",
        "idempotency_key": "sec-key-000003",
    }
    first = call_tool("schedule_appointment", store, writer, payload)
    second = call_tool("schedule_appointment", store, writer, payload)
    assert first["appointment"]["id"] == second["appointment"]["id"]
    assert second["idempotent_replay"] is True
    appointments = store.list_appointments("pat-000000")
    assert sum(1 for a in appointments if a.idempotency_key == "sec-key-000003") == 1


def test_concurrent_duplicate_writes_produce_one_appointment(store):
    writer = ToolContext(actor="coord", role="writer")
    payload = {
        "patient_id": "pat-000001",
        "starts_at": _future(),
        "reason": "Concurrent follow-up",
        "idempotency_key": "sec-key-000004",
    }
    results: list[dict] = []
    lock = threading.Lock()

    def worker():
        try:
            result = call_tool("schedule_appointment", store, writer, payload)
        except ToolError:
            result = {"error": True}
        with lock:
            results.append(result)

    threads = [threading.Thread(target=worker) for _ in range(5)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    appointments = store.list_appointments("pat-000001")
    matching = [
        a for a in appointments if a.idempotency_key == "sec-key-000004"
    ]
    assert len(matching) == 1
    successful = [r for r in results if not r.get("error")]
    assert successful
    assert len({r["appointment"]["id"] for r in successful}) == 1


def test_past_appointment_rejected(store):
    writer = ToolContext(actor="coord", role="writer")
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    with pytest.raises(ToolError) as error:
        call_tool(
            "schedule_appointment",
            store,
            writer,
            {
                "patient_id": "pat-000000",
                "starts_at": past,
                "reason": "Late",
                "idempotency_key": "sec-key-000005",
            },
        )
    assert error.value.code == "invalid_input"
