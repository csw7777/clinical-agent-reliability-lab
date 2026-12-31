"""Trajectory projection for compatibility with dsh-trajectory-diff.

Converts a workflow ``TrajectoryStep`` list into the semantic event shape
consumed by the trajectory-diff tool (``projectTrajectory`` /
``diffTrajectories``), so two workflow runs can be compared deterministically
and the first divergence located.

Event shape mirrors the DSH session events used by diff.ts:
``{type, seq, time, data}``. Volatile identity and timing are normalised away
by the diff tool itself; here we only map workflow steps onto stable event
types.
"""

from __future__ import annotations

from typing import Any

from .workflows import WorkflowResult

# Workflow step names map onto stable semantic event types. Unknown step names
# fall back to a generic event type so the projection never silently drops a
# step.
_STEP_EVENT_TYPE = {
    "lookup_patient": "workflow/lookup-patient",
    "list_observations": "workflow/list-observations",
    "summarize": "workflow/summarize",
    "retrieve": "workflow/retrieve",
    "generate": "workflow/generate",
    "validate_request": "workflow/validate-request",
    "approval_gate": "workflow/approval-gate",
    "schedule": "workflow/schedule",
}


def project_workflow_trajectory(
    result: WorkflowResult, session_id: str | None = None
) -> dict[str, Any]:
    """Project a workflow result into a trajectory document.

    The document shape matches ``TrajectoryDocument`` in diff.ts: a session id
    plus an ordered list of semantic events. Each event carries a monotonic
    ``seq``, a normalised ``time`` (zero, because workflow steps have no
    meaningful wall-clock identity for comparison), and a ``data`` payload.
    """
    events: list[dict[str, Any]] = []
    for index, step in enumerate(result.trajectory):
        events.append(
            {
                "type": _STEP_EVENT_TYPE.get(step.name, f"workflow/{step.name}"),
                "seq": index + 1,
                "time": 0,
                "data": {
                    "status": step.status,
                    **step.detail,
                },
            }
        )
    return {
        "sessionId": session_id or f"{result.workflow}-run",
        "workflow": result.workflow,
        "ok": result.ok,
        "events": events,
    }


def project_pair(
    left: WorkflowResult,
    right: WorkflowResult,
    left_id: str = "left",
    right_id: str = "right",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Project two workflow results into comparable trajectory documents."""
    return (
        project_workflow_trajectory(left, left_id),
        project_workflow_trajectory(right, right_id),
    )
