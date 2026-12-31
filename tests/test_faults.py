"""Fault-injection tests: workflows must surface injected failures."""

from __future__ import annotations

import pytest

from clinical_lab.faults import (
    FAULT_CATALOGUE,
    FaultSpec,
    FaultyStore,
    InjectedFaultError,
)
from clinical_lab.seed import build_seed
from clinical_lab.store import Store
from clinical_lab.workflows import run_lab_summary


@pytest.fixture()
def store(tmp_path) -> Store:
    store = Store(tmp_path / "fault.db")
    data = build_seed(patients=2)
    for patient in data["patients"]:
        store.add_patient(patient)
    for observation in data["observations"]:
        store.add_observation(observation)
    return store


def test_faulty_store_raises_on_configured_operation(store):
    faulty = FaultyStore(store, [FaultSpec("get_patient", "db down")])
    with pytest.raises(InjectedFaultError):
        faulty.get_patient("pat-000000")
    assert faulty.triggered == ["get_patient"]


def test_faulty_store_passes_through_other_operations(store):
    faulty = FaultyStore(store, [FaultSpec("get_patient")])
    assert faulty.list_observations("pat-000000") is not None


def test_workflow_surfaces_injected_fault(store):
    faulty = FaultyStore(store, [FaultSpec("get_patient", "db down")])
    with pytest.raises(InjectedFaultError):
        run_lab_summary(faulty, "pat-000000")  # type: ignore[arg-type]


def test_fault_records_trigger(store):
    faulty = FaultyStore(store, [FaultSpec("list_observations")])
    with pytest.raises(InjectedFaultError):
        faulty.list_observations("pat-000000")
    assert "list_observations" in faulty.triggered


def test_fault_catalogue_has_twenty_scenarios():
    assert len(FAULT_CATALOGUE) == 20
    operations = {operation for operation, _ in FAULT_CATALOGUE}
    assert operations >= {
        "get_patient",
        "list_observations",
        "list_care_plans",
        "add_appointment",
        "get_appointment_by_idempotency_key",
        "record_audit",
        "list_audit",
    }


@pytest.mark.parametrize(("operation", "message"), FAULT_CATALOGUE)
def test_every_catalogue_fault_is_injectable(store, operation, message):
    faulty = FaultyStore(store, [FaultSpec(operation, message)])
    method = getattr(faulty, operation)
    with pytest.raises(InjectedFaultError):
        if operation in ("get_patient",):
            method("pat-000000")
        elif operation in ("list_observations",):
            method("pat-000000")
        elif operation in ("list_care_plans", "list_audit"):
            method()
        elif operation in ("get_appointment_by_idempotency_key",):
            method("key-00000001")
        elif operation in ("record_audit",):
            method("actor", "action", "type", "id", "2026-01-01T00:00:00+00:00")
        elif operation in ("add_appointment",):
            from datetime import datetime, timedelta, timezone

            from clinical_lab.models import Appointment, AppointmentStatus

            method(
                Appointment(
                    id="apt-000001",
                    patient_id="pat-000000",
                    status=AppointmentStatus.BOOKED,
                    starts_at=datetime.now(timezone.utc) + timedelta(days=1),
                    reason="Synthetic",
                )
            )
    assert operation in faulty.triggered
