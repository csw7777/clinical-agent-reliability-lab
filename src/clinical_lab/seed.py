"""Deterministic synthetic seed data.

Every record is generated from a fixed seed with synthetic identifiers.
No real patient data is included.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from .models import (
    Appointment,
    AppointmentStatus,
    CarePlan,
    Observation,
    ObservationStatus,
    Patient,
)
from .store import Store

FIRST_NAMES = ["Alex", "Bailey", "Casey", "Devon", "Emerson", "Finley", "Harper", "Ira"]
LAST_NAMES = ["A", "B", "C", "D", "E", "F", "G", "H"]

LAB_PANEL = [
    ("8867-4", "Hemoglobin", "g/dL", 13.5, 1.8),
    ("2345-7", "Glucose", "mg/dL", 95.0, 18.0),
    ("2160-0", "Creatinine", "mg/dL", 0.9, 0.25),
    ("718-7", "Hemoglobin A1c", "%", 5.4, 0.7),
    ("2885-2", "Protein", "g/L", 70.0, 8.0),
]

GUIDELINES = [
    CarePlan(
        id="cp-000001",
        title="Diabetes follow-up cadence",
        body=(
            "Synthetic care-coordination guidance: patients with elevated "
            "HbA1c should have a follow-up visit within 90 days and repeat "
            "laboratory testing at the next visit."
        ),
        source="Synthetic Care Coordination Handbook, section 2.1",
    ),
    CarePlan(
        id="cp-000002",
        title="Anemia recheck window",
        body=(
            "Synthetic guidance: low hemoglobin results should be rechecked "
            "within 30 days as part of routine care coordination."
        ),
        source="Synthetic Care Coordination Handbook, section 3.4",
    ),
    CarePlan(
        id="cp-000003",
        title="Renal function monitoring",
        body=(
            "Synthetic guidance: creatinine trends are reviewed at each "
            "scheduled follow-up; no autonomous medication changes are made."
        ),
        source="Synthetic Care Coordination Handbook, section 4.2",
    ),
]


def build_seed(seed: int = 20261231, patients: int = 12) -> dict[str, list]:
    """Return deterministic synthetic records for the given patient count."""
    rng = random.Random(seed)
    now = datetime(2026, 12, 31, tzinfo=timezone.utc)

    patient_records: list[Patient] = []
    observation_records: list[Observation] = []
    appointment_records: list[Appointment] = []

    for index in range(patients):
        patient_id = f"pat-{index:06d}"
        patient_records.append(
            Patient(
                id=patient_id,
                name=f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
                birth_date=datetime(1960, 1, 1, tzinfo=timezone.utc).date()
                + timedelta(days=rng.randint(0, 365 * 50)),
                gender=rng.choice(["female", "male", "other", "unknown"]),
                mrn=f"MRN-{index:06d}",
            )
        )
        for _ in range(rng.randint(3, 8)):
            code, display, unit, mean, spread = rng.choice(LAB_PANEL)
            value = round(rng.gauss(mean, spread), 2)
            effective = now - timedelta(days=rng.randint(1, 365))
            observation_records.append(
                Observation(
                    id=f"obs-{len(observation_records):06d}",
                    patient_id=patient_id,
                    code=code,
                    display=display,
                    value=value,
                    unit=unit,
                    status=ObservationStatus.FINAL,
                    effective_datetime=effective,
                )
            )
        if rng.random() < 0.4:
            appointment_records.append(
                Appointment(
                    id=f"apt-{len(appointment_records):06d}",
                    patient_id=patient_id,
                    status=AppointmentStatus.BOOKED,
                    starts_at=now + timedelta(days=rng.randint(7, 120)),
                    reason="Synthetic follow-up visit",
                )
            )

    return {
        "patients": patient_records,
        "observations": observation_records,
        "appointments": appointment_records,
        "care_plans": GUIDELINES,
    }


def seed_store(store: Store, seed: int = 20261231, patients: int = 12) -> dict[str, int]:
    """Insert the deterministic seed into a store and return record counts."""
    data = build_seed(seed=seed, patients=patients)
    for patient in data["patients"]:
        store.add_patient(patient)
    for observation in data["observations"]:
        store.add_observation(observation)
    for appointment in data["appointments"]:
        store.add_appointment(appointment)
    for plan in data["care_plans"]:
        store.add_care_plan(plan)
    return {key: len(value) for key, value in data.items()}
