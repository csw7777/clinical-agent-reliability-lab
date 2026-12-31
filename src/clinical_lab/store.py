"""SQLite persistence for the synthetic FHIR-inspired model."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .models import Appointment, CarePlan, Observation, Patient

SCHEMA = """
CREATE TABLE IF NOT EXISTS patients (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    birth_date TEXT NOT NULL,
    gender TEXT NOT NULL,
    mrn TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS observations (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL REFERENCES patients(id),
    code TEXT NOT NULL,
    display TEXT NOT NULL,
    value REAL NOT NULL,
    unit TEXT NOT NULL,
    status TEXT NOT NULL,
    effective_datetime TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_observations_patient
    ON observations(patient_id, effective_datetime);
CREATE TABLE IF NOT EXISTS appointments (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL REFERENCES patients(id),
    status TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    reason TEXT NOT NULL,
    idempotency_key TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS care_plans (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


class Store:
    """Thin SQLite wrapper returning validated domain models."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        if str(self.path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(SCHEMA)
        self._conn.commit()
        # SQLite connections are not safe for concurrent use; serialise all
        # access so multi-threaded callers cannot interleave statements.
        self._lock = threading.RLock()

    def close(self) -> None:
        self._conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    # -- patients ---------------------------------------------------------

    def add_patient(self, patient: Patient) -> None:
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO patients (id, name, birth_date, gender, mrn) "
                "VALUES (?, ?, ?, ?, ?)",
                (patient.id, patient.name, patient.birth_date.isoformat(),
                 patient.gender, patient.mrn),
            )

    def get_patient(self, patient_id: str) -> Patient | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM patients WHERE id = ?", (patient_id,)
            ).fetchone()
        if row is None:
            return None
        return Patient(
            id=row["id"],
            name=row["name"],
            birth_date=row["birth_date"],
            gender=row["gender"],
            mrn=row["mrn"],
        )

    def list_patients(self) -> list[Patient]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM patients ORDER BY id"
            ).fetchall()
        return [
            Patient(
                id=r["id"], name=r["name"], birth_date=r["birth_date"],
                gender=r["gender"], mrn=r["mrn"],
            )
            for r in rows
        ]

    # -- observations -----------------------------------------------------

    def add_observation(self, observation: Observation) -> None:
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO observations (id, patient_id, code, display, value, "
                "unit, status, effective_datetime) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    observation.id, observation.patient_id, observation.code,
                    observation.display, observation.value, observation.unit,
                    observation.status.value,
                    observation.effective_datetime.isoformat(),
                ),
            )

    def list_observations(
        self, patient_id: str, limit: int = 100
    ) -> list[Observation]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM observations WHERE patient_id = ? "
                "ORDER BY effective_datetime DESC LIMIT ?",
                (patient_id, limit),
            ).fetchall()
        from datetime import datetime

        return [
            Observation(
                id=r["id"], patient_id=r["patient_id"], code=r["code"],
                display=r["display"], value=r["value"], unit=r["unit"],
                status=r["status"],
                effective_datetime=datetime.fromisoformat(r["effective_datetime"]),
            )
            for r in rows
        ]

    # -- appointments -----------------------------------------------------

    def add_appointment(self, appointment: Appointment) -> None:
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO appointments (id, patient_id, status, starts_at, "
                "reason, idempotency_key) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    appointment.id, appointment.patient_id,
                    appointment.status.value, appointment.starts_at.isoformat(),
                    appointment.reason, appointment.idempotency_key,
                ),
            )

    def get_appointment_by_idempotency_key(
        self, key: str
    ) -> Appointment | None:
        from datetime import datetime

        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM appointments WHERE idempotency_key = ?", (key,)
            ).fetchone()
        if row is None:
            return None
        return Appointment(
            id=row["id"], patient_id=row["patient_id"], status=row["status"],
            starts_at=datetime.fromisoformat(row["starts_at"]),
            reason=row["reason"], idempotency_key=row["idempotency_key"],
        )

    def list_appointments(self, patient_id: str) -> list[Appointment]:
        from datetime import datetime

        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM appointments WHERE patient_id = ? ORDER BY starts_at",
                (patient_id,),
            ).fetchall()
        return [
            Appointment(
                id=r["id"], patient_id=r["patient_id"], status=r["status"],
                starts_at=datetime.fromisoformat(r["starts_at"]),
                reason=r["reason"], idempotency_key=r["idempotency_key"],
            )
            for r in rows
        ]

    # -- care plans -------------------------------------------------------

    def add_care_plan(self, plan: CarePlan) -> None:
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO care_plans (id, title, body, source) "
                "VALUES (?, ?, ?, ?)",
                (plan.id, plan.title, plan.body, plan.source),
            )

    def list_care_plans(self) -> list[CarePlan]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM care_plans ORDER BY id"
            ).fetchall()
        return [
            CarePlan(id=r["id"], title=r["title"], body=r["body"], source=r["source"])
            for r in rows
        ]

    def get_care_plan(self, plan_id: str) -> CarePlan | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM care_plans WHERE id = ?", (plan_id,)
            ).fetchone()
        if row is None:
            return None
        return CarePlan(
            id=row["id"], title=row["title"], body=row["body"], source=row["source"]
        )

    # -- audit ------------------------------------------------------------

    def record_audit(
        self, actor: str, action: str, resource_type: str, resource_id: str,
        created_at: str,
    ) -> None:
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO audit_log (actor, action, resource_type, "
                "resource_id, created_at) VALUES (?, ?, ?, ?, ?)",
                (actor, action, resource_type, resource_id, created_at),
            )

    def list_audit(self, limit: int = 200) -> list[dict[str, object]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]
