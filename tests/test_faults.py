"""Fault-injection tests: workflows must surface injected failures."""

from __future__ import annotations

import pytest

from clinical_lab.faults import FaultSpec, FaultyStore, InjectedFaultError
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
