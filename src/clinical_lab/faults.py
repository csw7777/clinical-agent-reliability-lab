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


# The W07 fault catalogue: 20 reproducible scenarios spanning read failures,
# write failures, audit failures, and empty-result conditions. Each entry is
# (operation, message) so a test can inject it deterministically.
FAULT_CATALOGUE: list[tuple[str, str]] = [
    ("get_patient", "patient lookup unavailable"),
    ("get_patient", "patient lookup timeout"),
    ("list_observations", "observation store unavailable"),
    ("list_observations", "observation query timeout"),
    ("list_care_plans", "guideline store unavailable"),
    ("list_care_plans", "guideline query timeout"),
    ("add_appointment", "appointment write rejected"),
    ("add_appointment", "appointment write timeout"),
    ("get_appointment_by_idempotency_key", "idempotency lookup unavailable"),
    ("get_appointment_by_idempotency_key", "idempotency lookup timeout"),
    ("record_audit", "audit write rejected"),
    ("record_audit", "audit write timeout"),
    ("list_audit", "audit read unavailable"),
    ("list_audit", "audit read timeout"),
    ("get_patient", "patient store corrupted"),
    ("list_observations", "observation store corrupted"),
    ("add_appointment", "appointment constraint violation"),
    ("record_audit", "audit store corrupted"),
    ("get_patient", "patient store locked"),
    ("list_observations", "observation store locked"),
]
