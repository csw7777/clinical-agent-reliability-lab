"""Deterministic fault injection for reliability testing.

Wraps a store so specific operations can be forced to fail, letting the test
suite verify that workflows surface failures instead of silently succeeding.
All behaviour is synthetic and reproducible.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .models import Appointment, CarePlan, Observation, Patient
from .store import Store


@dataclass
class FaultSpec:
    """Which operation to fail and how."""

    operation: str
    message: str = "injected fault"


class InjectedFaultError(RuntimeError):
    """Raised when a fault is triggered."""


class FaultyStore:
    """Store proxy that raises on configured operations."""

    def __init__(self, store: Store, faults: list[FaultSpec]) -> None:
        self._store = store
        self._faults = {fault.operation: fault for fault in faults}
        self.triggered: list[str] = []

    def _maybe_fail(self, operation: str) -> None:
        fault = self._faults.get(operation)
        if fault is not None:
            self.triggered.append(operation)
            raise InjectedFaultError(fault.message)

    # -- delegated read/write API -------------------------------------

    def get_patient(self, patient_id: str) -> Patient | None:
        self._maybe_fail("get_patient")
        return self._store.get_patient(patient_id)

    def list_observations(self, patient_id: str, limit: int = 100) -> list[Observation]:
        self._maybe_fail("list_observations")
        return self._store.list_observations(patient_id, limit=limit)

    def list_care_plans(self) -> list[CarePlan]:
        self._maybe_fail("list_care_plans")
        return self._store.list_care_plans()

    def add_appointment(self, appointment: Appointment) -> None:
        self._maybe_fail("add_appointment")
        self._store.add_appointment(appointment)

    def get_appointment_by_idempotency_key(self, key: str) -> Appointment | None:
        self._maybe_fail("get_appointment_by_idempotency_key")
        return self._store.get_appointment_by_idempotency_key(key)

    def record_audit(self, *args: Any, **kwargs: Any) -> None:
        self._maybe_fail("record_audit")
        self._store.record_audit(*args, **kwargs)

    def list_audit(self, limit: int = 200) -> list[dict[str, object]]:
        self._maybe_fail("list_audit")
        return self._store.list_audit(limit=limit)
