"""Deterministic clinical-operations workflows with trajectory recording.

Three workflows are implemented, matching the W07 scope:

1. ``lab_summary`` — aggregate a patient's recent observations into a
   structured summary.
2. ``guideline_qa`` — answer an operational question with retrieved, cited
   guidelines, abstaining when evidence is insufficient.
3. ``follow_up_scheduling`` — coordinate a follow-up appointment with an
   explicit approval gate for the write.

Every step appends to a trajectory so runs can be replayed deterministically
and compared with the trajectory-diff tooling. All data is synthetic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from .retrieval import GuidelineIndex, LexicalOverlapReranker
from .store import Store
from .tools import ToolContext, ToolError, call_tool


@dataclass
class TrajectoryStep:
    """One recorded step in a workflow run."""

    name: str
    status: str
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass
class WorkflowResult:
    """Outcome of a workflow run with its full trajectory."""

    workflow: str
    ok: bool
    output: dict[str, Any]
    trajectory: list[TrajectoryStep]


def _step(name: str, status: str, **detail: Any) -> TrajectoryStep:
    return TrajectoryStep(name=name, status=status, detail=detail)


def run_lab_summary(store: Store, patient_id: str) -> WorkflowResult:
    """Aggregate recent observations for one synthetic patient."""
    trajectory: list[TrajectoryStep] = []
    trajectory.append(_step("lookup_patient", "start", patient_id=patient_id))
    patient = store.get_patient(patient_id)
    if patient is None:
        trajectory.append(_step("lookup_patient", "not_found", patient_id=patient_id))
        return WorkflowResult(
            workflow="lab_summary",
            ok=False,
            output={"error": f"patient {patient_id} not found"},
            trajectory=trajectory,
        )
    trajectory.append(_step("lookup_patient", "ok", patient_id=patient_id))

    trajectory.append(_step("list_observations", "start", patient_id=patient_id))
    observations = store.list_observations(patient_id, limit=20)
    trajectory.append(
        _step("list_observations", "ok", count=len(observations))
    )

    by_display: dict[str, list[float]] = {}
    for observation in observations:
        by_display.setdefault(observation.display, []).append(observation.value)
    summary = {
        display: {"count": len(values), "latest": values[0]}
        for display, values in by_display.items()
    }
    trajectory.append(_step("summarize", "ok", groups=len(summary)))
    return WorkflowResult(
        workflow="lab_summary",
        ok=True,
        output={"patient_id": patient_id, "summary": summary},
        trajectory=trajectory,
    )


def run_guideline_qa(
    index: GuidelineIndex, question: str
) -> WorkflowResult:
    """Answer an operational question with cited synthetic guidelines."""
    trajectory: list[TrajectoryStep] = []
    trajectory.append(_step("retrieve", "start", question=question))
    reranker = LexicalOverlapReranker()
    chunks = index.search(question, k=3, reranker=reranker, min_overlap=0.25)
    trajectory.append(_step("retrieve", "ok", hits=len(chunks)))

    if not chunks:
        trajectory.append(_step("generate", "abstain"))
        return WorkflowResult(
            workflow="guideline_qa",
            ok=True,
            output={"answer": None, "abstained": True, "citations": []},
            trajectory=trajectory,
        )

    best = chunks[0]
    trajectory.append(_step("generate", "ok", cited=best.guideline_id))
    return WorkflowResult(
        workflow="guideline_qa",
        ok=True,
        output={
            "answer": best.text.split(".")[0] + ".",
            "abstained": False,
            "citations": [
                {
                    "guideline_id": best.guideline_id,
                    "title": best.title,
                    "source": best.source,
                }
            ],
        },
        trajectory=trajectory,
    )


def run_follow_up_scheduling(
    store: Store,
    context: ToolContext,
    patient_id: str,
    reason: str,
    approved: bool,
) -> WorkflowResult:
    """Coordinate a follow-up appointment behind an approval gate."""
    trajectory: list[TrajectoryStep] = []
    trajectory.append(
        _step("validate_request", "start", patient_id=patient_id)
    )
    if store.get_patient(patient_id) is None:
        trajectory.append(
            _step("validate_request", "not_found", patient_id=patient_id)
        )
        return WorkflowResult(
            workflow="follow_up_scheduling",
            ok=False,
            output={"error": f"patient {patient_id} not found"},
            trajectory=trajectory,
        )
    trajectory.append(_step("validate_request", "ok", patient_id=patient_id))

    trajectory.append(_step("approval_gate", "start", approved=approved))
    if not approved:
        trajectory.append(_step("approval_gate", "denied"))
        return WorkflowResult(
            workflow="follow_up_scheduling",
            ok=False,
            output={"error": "write requires explicit approval"},
            trajectory=trajectory,
        )
    trajectory.append(_step("approval_gate", "approved"))

    future = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    trajectory.append(_step("schedule", "start"))
    try:
        result = call_tool(
            "schedule_appointment",
            store,
            context,
            {
                "patient_id": patient_id,
                "starts_at": future,
                "reason": reason,
                "idempotency_key": f"wf-{patient_id}-{abs(hash(reason)) % 10**8:08d}",
            },
        )
    except ToolError as error:
        trajectory.append(_step("schedule", "error", code=error.code))
        return WorkflowResult(
            workflow="follow_up_scheduling",
            ok=False,
            output={"error": error.message},
            trajectory=trajectory,
        )
    trajectory.append(
        _step(
            "schedule",
            "ok",
            appointment_id=result["appointment"]["id"],
            idempotent_replay=result["idempotent_replay"],
        )
    )
    return WorkflowResult(
        workflow="follow_up_scheduling",
        ok=True,
        output=result,
        trajectory=trajectory,
    )


def replay(
    workflow: str,
    store: Store | None = None,
    index: GuidelineIndex | None = None,
    **kwargs: Any,
) -> WorkflowResult:
    """Deterministically re-run a recorded workflow by name."""
    if workflow == "lab_summary":
        if store is None:
            raise ValueError("lab_summary requires a store")
        return run_lab_summary(store, kwargs["patient_id"])
    if workflow == "guideline_qa":
        if index is None:
            raise ValueError("guideline_qa requires an index")
        return run_guideline_qa(index, kwargs["question"])
    if workflow == "follow_up_scheduling":
        if store is None or "context" not in kwargs:
            raise ValueError("follow_up_scheduling requires store and context")
        return run_follow_up_scheduling(
            store,
            kwargs["context"],
            kwargs["patient_id"],
            kwargs["reason"],
            kwargs.get("approved", False),
        )
    raise ValueError(f"unknown workflow {workflow}")
