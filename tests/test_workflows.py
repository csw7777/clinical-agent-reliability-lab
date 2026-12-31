"""Workflow tests: determinism, approval gates, and trajectory recording."""

from __future__ import annotations

import pytest

from clinical_lab.guidelines import load_guidelines
from clinical_lab.retrieval import GuidelineIndex
from clinical_lab.seed import build_seed
from clinical_lab.store import Store
from clinical_lab.tools import ToolContext
from clinical_lab.workflows import (
    run_follow_up_scheduling,
    run_guideline_qa,
    run_lab_summary,
)


@pytest.fixture()
def store(tmp_path) -> Store:
    store = Store(tmp_path / "wf.db")
    data = build_seed(patients=3)
    for patient in data["patients"]:
        store.add_patient(patient)
    for observation in data["observations"]:
        store.add_observation(observation)
    for plan in data["care_plans"]:
        store.add_care_plan(plan)
    return store


@pytest.fixture()
def index() -> GuidelineIndex:
    idx = GuidelineIndex()
    for plan in load_guidelines():
        idx.add(plan.id, plan.title, plan.source, plan.body)
    return idx


def test_lab_summary_records_trajectory(store):
    result = run_lab_summary(store, "pat-000000")
    assert result.ok
    names = [step.name for step in result.trajectory]
    assert names == [
        "lookup_patient",
        "lookup_patient",
        "list_observations",
        "list_observations",
        "summarize",
    ]
    assert result.output["patient_id"] == "pat-000000"


def test_lab_summary_missing_patient(store):
    result = run_lab_summary(store, "pat-999999")
    assert not result.ok
    assert result.trajectory[-1].status == "not_found"


def test_guideline_qa_cites_supporting_guideline(index):
    result = run_guideline_qa(index, "How soon should elevated HbA1c be seen?")
    assert result.ok
    assert not result.output["abstained"]
    assert result.output["citations"][0]["guideline_id"] == "cp-000001"


def test_guideline_qa_abstains_without_evidence(index):
    result = run_guideline_qa(index, "quantum teleportation policy")
    assert result.ok
    assert result.output["abstained"] is True
    assert result.output["citations"] == []


def test_follow_up_requires_approval(store):
    context = ToolContext(actor="coordinator", role="writer")
    result = run_follow_up_scheduling(
        store, context, "pat-000000", "Follow-up", approved=False
    )
    assert not result.ok
    assert result.trajectory[-1].status == "denied"


def test_follow_up_approved_schedules(store):
    context = ToolContext(actor="coordinator", role="writer")
    result = run_follow_up_scheduling(
        store, context, "pat-000000", "Follow-up", approved=True
    )
    assert result.ok
    assert result.output["appointment"]["status"] == "booked"
    assert result.trajectory[-1].status == "ok"


def test_follow_up_reader_cannot_write(store):
    context = ToolContext(actor="nurse", role="reader")
    result = run_follow_up_scheduling(
        store, context, "pat-000000", "Follow-up", approved=True
    )
    assert not result.ok
    assert result.trajectory[-1].status == "error"


def test_trajectory_is_deterministic(store):
    first = run_lab_summary(store, "pat-000001")
    second = run_lab_summary(store, "pat-000001")
    assert [
        (s.name, s.status) for s in first.trajectory
    ] == [(s.name, s.status) for s in second.trajectory]
