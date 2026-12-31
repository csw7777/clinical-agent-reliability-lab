"""Trajectory projection tests for dsh-trajectory-diff compatibility."""

from __future__ import annotations

import pytest

from clinical_lab.seed import build_seed
from clinical_lab.store import Store
from clinical_lab.tools import ToolContext
from clinical_lab.trajectory import project_pair, project_workflow_trajectory
from clinical_lab.workflows import (
    run_follow_up_scheduling,
    run_lab_summary,
)


@pytest.fixture()
def store(tmp_path) -> Store:
    store = Store(tmp_path / "traj.db")
    data = build_seed(patients=2)
    for patient in data["patients"]:
        store.add_patient(patient)
    for observation in data["observations"]:
        store.add_observation(observation)
    return store


def test_projection_is_deterministic(store):
    first = run_lab_summary(store, "pat-000000")
    second = run_lab_summary(store, "pat-000000")
    assert project_workflow_trajectory(first) == project_workflow_trajectory(second)


def test_projection_event_shape(store):
    result = run_lab_summary(store, "pat-000000")
    document = project_workflow_trajectory(result, "session-1")
    assert document["sessionId"] == "session-1"
    assert document["workflow"] == "lab_summary"
    for index, event in enumerate(document["events"]):
        assert event["seq"] == index + 1
        assert event["time"] == 0
        assert "status" in event["data"]


def test_projection_distinguishes_outcomes(store):
    approved = run_follow_up_scheduling(
        store,
        ToolContext(actor="coordinator", role="writer"),
        "pat-000000",
        "Follow-up",
        approved=True,
    )
    denied = run_follow_up_scheduling(
        store,
        ToolContext(actor="coordinator", role="writer"),
        "pat-000000",
        "Follow-up",
        approved=False,
    )
    left, right = project_pair(approved, denied)
    assert left["events"] != right["events"]
    # The approval gate is where the two trajectories diverge: the approved run
    # records an "approved" outcome while the denied run stops at "denied".
    left_statuses = [e["data"]["status"] for e in left["events"]]
    right_statuses = [e["data"]["status"] for e in right["events"]]
    assert "approved" in left_statuses
    assert "denied" in right_statuses
    assert "approved" not in right_statuses


def test_missing_patient_projection_marks_not_found(store):
    result = run_lab_summary(store, "pat-999999")
    document = project_workflow_trajectory(result)
    assert document["ok"] is False
    assert document["events"][-1]["data"]["status"] == "not_found"
