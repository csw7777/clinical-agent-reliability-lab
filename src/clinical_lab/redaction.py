"""Deterministic redaction for audit logs and reports.

Clinical-operations records can contain identifiers that must not leak into
audit trails or shared reports. This module masks known identifier shapes
while preserving enough structure for debugging. All data is synthetic.
"""

from __future__ import annotations

import re

# Synthetic identifier shapes used across the lab.
_PATIENT_ID = re.compile(r"pat-\d{6}")
_MRN = re.compile(r"MRN-\d{6}X?")
_OBSERVATION_ID = re.compile(r"obs-\d{6}")
_APPOINTMENT_ID = re.compile(r"apt-[0-9a-f]{6,12}")
_ENCOUNTER_ID = re.compile(r"enc-\d{6}")


def _mask(match: re.Match[str]) -> str:
    value = match.group(0)
    prefix, _, digits = value.partition("-")
    if not digits:
        return "***"
    return f"{prefix}-{'*' * len(digits)}"


def redact_identifiers(text: str) -> str:
    """Mask patient, MRN, observation, appointment, and encounter identifiers."""
    text = _PATIENT_ID.sub(_mask, text)
    text = _MRN.sub(_mask, text)
    text = _OBSERVATION_ID.sub(_mask, text)
    text = _APPOINTMENT_ID.sub(_mask, text)
    text = _ENCOUNTER_ID.sub(_mask, text)
    return text


def redact_audit_entry(entry: dict[str, object]) -> dict[str, object]:
    """Return a redacted copy of one audit log entry."""
    return {
        key: redact_identifiers(str(value)) if isinstance(value, str) else value
        for key, value in entry.items()
    }
