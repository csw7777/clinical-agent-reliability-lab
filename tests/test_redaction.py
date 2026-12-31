"""Redaction tests: identifiers must be masked in audit output."""

from __future__ import annotations

from clinical_lab.redaction import redact_audit_entry, redact_identifiers


def test_patient_id_masked():
    assert redact_identifiers("patient pat-000001 seen") == "patient pat-****** seen"


def test_mrn_masked():
    assert redact_identifiers("MRN-000012") == "MRN-******"
    assert redact_identifiers("MRN-000012X") == "MRN-*******"


def test_observation_and_encounter_masked():
    assert redact_identifiers("obs-000123 enc-000045") == "obs-****** enc-******"


def test_appointment_masked():
    assert redact_identifiers("apt-abcdef012345") == "apt-************"


def test_audit_entry_redacted():
    entry = {
        "id": 1,
        "actor": "nurse-1",
        "action": "get_patient:read",
        "resource_type": "patient",
        "resource_id": "pat-000001",
        "created_at": "2026-12-31T00:00:00+00:00",
    }
    redacted = redact_audit_entry(entry)
    assert redacted["resource_id"] == "pat-******"
    assert redacted["actor"] == "nurse-1"
    assert redacted["id"] == 1


def test_non_identifier_text_untouched():
    assert redact_identifiers("follow-up visit scheduled") == "follow-up visit scheduled"
