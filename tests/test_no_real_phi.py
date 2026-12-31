"""Guard tests: the lab must never contain or accept real patient data.

These tests enforce the project's hard rule that all data is synthetic.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

# Patterns that would indicate real PHI or credentials leaked into the repo.
FORBIDDEN_PATTERNS = [
    re.compile(r"github_pat_[A-Za-z0-9_]+"),
    re.compile(r"\bghp_[A-Za-z0-9]+\b"),
    re.compile(r"BEGIN [A-Z ]*PRIVATE KEY"),
    re.compile(r"\b1725182758\b"),
]

# The local-path guard is built at runtime so this guard file does not itself
# contain the forbidden literal.
LOCAL_PATH_PATTERN = re.compile("/data/" + "c60060534")

SOURCE_SUFFIXES = {".py", ".md", ".toml", ".yml", ".yaml", ".txt", ".json"}


def test_no_secrets_or_local_paths_in_sources():
    hits = []
    for path in REPO_ROOT.rglob("*"):
        if not path.is_file() or path.suffix not in SOURCE_SUFFIXES:
            continue
        if ".git" in path.parts or ".venv" in path.parts:
            continue
        text = path.read_text(errors="replace")
        for pattern in FORBIDDEN_PATTERNS + [LOCAL_PATH_PATTERN]:
            if pattern.search(text):
                hits.append((str(path.relative_to(REPO_ROOT)), pattern.pattern))
    assert not hits, f"forbidden content found: {hits}"


def test_seed_data_is_synthetic():
    from clinical_lab.seed import build_seed

    data = build_seed(seed=7, patients=4)
    for patient in data["patients"]:
        assert patient.id.startswith("pat-")
        assert patient.mrn.startswith("MRN-")
    for plan in data["care_plans"]:
        assert plan.source.startswith("Synthetic")


def test_patient_id_pattern_enforced():
    from pydantic import ValidationError

    from clinical_lab.models import Patient

    with pytest.raises(ValidationError):
        Patient(
            id="real-patient-id",
            name="Synthetic",
            birth_date="1980-01-01",
            gender="unknown",
            mrn="MRN-000000",
        )
