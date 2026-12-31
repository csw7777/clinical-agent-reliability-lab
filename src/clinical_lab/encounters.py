"""Synthetic encounter corpus generation with deterministic perturbations.

W06 requires 100+ synthetic encounters plus realistic data-quality stresses:

- similar identifiers (near-duplicate MRNs and patient ids)
- missing fields (absent lab values, blank follow-up plans)
- out-of-range and implausible values that a reliability lab must flag rather
  than silently trust

Every record is generated from a fixed seed. No real patient data is used.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from .models import Observation, ObservationStatus, Patient

FIRST_NAMES = ["Alex", "Bailey", "Casey", "Devon", "Emerson", "Finley", "Harper", "Ira"]
LAST_NAMES = ["A", "B", "C", "D", "E", "F", "G", "H"]

LAB_PANEL = [
    ("8867-4", "Hemoglobin", "g/dL", 13.5, 1.8),
    ("2345-7", "Glucose", "mg/dL", 95.0, 18.0),
    ("2160-0", "Creatinine", "mg/dL", 0.9, 0.25),
    ("718-7", "Hemoglobin A1c", "%", 5.4, 0.7),
    ("2885-2", "Protein", "g/L", 70.0, 8.0),
]


@dataclass
class EncounterRecord:
    """One synthetic encounter with its observations and data-quality flags."""

    encounter_id: str
    patient_id: str
    opened_at: datetime
    observations: list[Observation] = field(default_factory=list)
    follow_up_plan: str | None = None
    quality_flags: list[str] = field(default_factory=list)


def _make_patient(rng: random.Random, index: int) -> Patient:
    return Patient(
        id=f"pat-{index:06d}",
        name=f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
        birth_date=datetime(1960, 1, 1, tzinfo=timezone.utc).date()
        + timedelta(days=rng.randint(0, 365 * 50)),
        gender=rng.choice(["female", "male", "other", "unknown"]),
        mrn=f"MRN-{index:06d}",
    )


def build_encounters(
    seed: int = 20261231, count: int = 120
) -> tuple[list[Patient], list[EncounterRecord]]:
    """Generate a deterministic synthetic encounter corpus."""
    rng = random.Random(seed)
    now = datetime(2026, 12, 31, tzinfo=timezone.utc)

    patients: list[Patient] = []
    encounters: list[EncounterRecord] = []

    for index in range(count):
        patient = _make_patient(rng, index)
        patients.append(patient)

        record = EncounterRecord(
            encounter_id=f"enc-{index:06d}",
            patient_id=patient.id,
            opened_at=now - timedelta(days=rng.randint(0, 365)),
        )

        for _ in range(rng.randint(2, 7)):
            code, display, unit, mean, spread = rng.choice(LAB_PANEL)
            value = round(rng.gauss(mean, spread), 2)
            record.observations.append(
                Observation(
                    id=f"obs-{len(encounters) * 10 + len(record.observations):06d}",
                    patient_id=patient.id,
                    code=code,
                    display=display,
                    value=value,
                    unit=unit,
                    status=ObservationStatus.FINAL,
                    effective_datetime=record.opened_at
                    + timedelta(days=rng.randint(0, 30)),
                )
            )

        # Deterministic data-quality stresses applied to a fraction of records.
        stress = rng.random()
        if stress < 0.10:
            record.follow_up_plan = None
            record.quality_flags.append("missing_follow_up_plan")
        if stress >= 0.10 and stress < 0.18:
            # Drop one lab value to simulate a missing result.
            if record.observations:
                record.observations.pop(rng.randrange(len(record.observations)))
                record.quality_flags.append("missing_lab_value")
        if stress >= 0.18 and stress < 0.26:
            # Inject a near-duplicate MRN to stress identifier matching.
            patient.mrn = f"MRN-{index:06d}X"
            record.quality_flags.append("similar_identifier")
        if stress >= 0.26 and stress < 0.32:
            # Inject an implausibly large value that must be flagged.
            if record.observations:
                record.observations[0].value = 99999.99
                record.quality_flags.append("implausible_value")

        encounters.append(record)

    return patients, encounters


def corpus_statistics(encounters: list[EncounterRecord]) -> dict[str, object]:
    """Summarize corpus size and data-quality coverage for the evaluation report."""
    flagged = sum(1 for e in encounters if e.quality_flags)
    flag_counts: dict[str, int] = {}
    for encounter in encounters:
        for flag in encounter.quality_flags:
            flag_counts[flag] = flag_counts.get(flag, 0) + 1
    return {
        "encounters": len(encounters),
        "patients": len({e.patient_id for e in encounters}),
        "observations": sum(len(e.observations) for e in encounters),
        "flagged_encounters": flagged,
        "flag_counts": flag_counts,
    }
