"""FastAPI service exposing the typed tools with role-based access."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from .encounters import build_encounters, corpus_statistics
from .evaluation import (
    DEFAULT_EVAL_QUERIES,
    evaluate_corpus,
    evaluate_with_corpus_stress,
)
from .guidelines import load_guidelines
from .labels import CITATION_LABELS, label_coverage
from .metrics import build_report, measure_workflow_latency
from .redaction import redact_audit_entry
from .retrieval import GuidelineIndex
from .seed import seed_store
from .store import Store
from .tools import ALL_TOOLS, ToolContext, ToolError, call_tool
from .workflows import run_guideline_qa, run_lab_summary


class ToolCallRequest(BaseModel):
    tool: str = Field(min_length=1, max_length=64)
    payload: dict[str, Any] = Field(default_factory=dict)
    actor: str = Field(min_length=1, max_length=64)
    role: str = Field(default="reader", pattern="^(reader|writer|admin)$")


def create_app(database_path: str | None = None, seed: bool = True) -> FastAPI:
    """Build the FastAPI app with an optionally seeded store."""
    path = database_path or os.environ.get(
        "CLINICAL_LAB_DB", str(Path.home() / ".clinical_lab" / "lab.db")
    )
    store = Store(path)
    if seed and not store.list_patients():
        seed_store(store)
    for plan in load_guidelines():
        if store.get_care_plan(plan.id) is None:
            store.add_care_plan(plan)

    guideline_index = GuidelineIndex()
    for plan in store.list_care_plans():
        guideline_index.add(plan.id, plan.title, plan.source, plan.body)

    app = FastAPI(
        title="Clinical Agent Reliability Lab",
        version="0.1.0",
        description=(
            "Synthetic-data engineering lab for tool-using clinical-operations "
            "workflows. Not for medical use."
        ),
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/tools")
    def list_tools() -> dict[str, list[str]]:
        return {
            "read": sorted(ALL_TOOLS),
            "write": sorted(name for name, tool in ALL_TOOLS.items() if tool.write),
        }

    @app.post("/tools/call")
    def call(
        request: ToolCallRequest,
        x_audit_actor: str | None = Header(default=None),
    ) -> dict[str, Any]:
        context = ToolContext(actor=request.actor, role=request.role)  # type: ignore[arg-type]
        try:
            result = call_tool(request.tool, store, context, request.payload)
        except ToolError as error:
            status = {
                "invalid_input": 422,
                "forbidden": 403,
                "not_found": 404,
                "unknown_tool": 404,
            }.get(error.code, 400)
            raise HTTPException(status_code=status, detail=error.message) from error
        return {"tool": request.tool, "result": result}

    @app.get("/audit")
    def audit(limit: int = 50) -> dict[str, list[dict[str, object]]]:
        entries = store.list_audit(limit=max(1, min(limit, 200)))
        return {"entries": [redact_audit_entry(entry) for entry in entries]}

    @app.get("/evaluation/metrics")
    def evaluation_metrics() -> dict[str, object]:
        return evaluate_corpus(guideline_index)

    @app.get("/evaluation/queries")
    def evaluation_queries() -> dict[str, list[dict[str, object]]]:
        return {
            "queries": [
                {
                    "query": q.query,
                    "expected_guideline_ids": list(q.expected_guideline_ids),
                    "should_abstain": q.should_abstain,
                }
                for q in DEFAULT_EVAL_QUERIES
            ]
        }

    @app.get("/corpus/statistics")
    def corpus_statistics_endpoint() -> dict[str, object]:
        _, encounters = build_encounters(count=120)
        return corpus_statistics(encounters)

    @app.get("/evaluation/stress-report")
    def evaluation_stress_report() -> dict[str, object]:
        _, encounters = build_encounters(count=120)
        return evaluate_with_corpus_stress(guideline_index, encounters)

    @app.get("/evaluation/labels")
    def evaluation_labels() -> dict[str, object]:
        return {
            "coverage": label_coverage(),
            "labels": [
                {
                    "query": label.query,
                    "supporting_guideline_ids": list(
                        label.supporting_guideline_ids
                    ),
                    "forbidden_guideline_ids": list(
                        label.forbidden_guideline_ids
                    ),
                    "should_abstain": label.should_abstain,
                }
                for label in CITATION_LABELS
            ],
        }

    @app.get("/workflows/lab-summary/{patient_id}")
    def workflow_lab_summary(patient_id: str) -> dict[str, object]:
        result = run_lab_summary(store, patient_id)
        return {
            "ok": result.ok,
            "output": result.output,
            "trajectory": [
                {"name": s.name, "status": s.status} for s in result.trajectory
            ],
        }

    @app.get("/workflows/guideline-qa")
    def workflow_guideline_qa(question: str) -> dict[str, object]:
        result = run_guideline_qa(guideline_index, question)
        return {
            "ok": result.ok,
            "output": result.output,
            "trajectory": [
                {"name": s.name, "status": s.status} for s in result.trajectory
            ],
        }

    @app.get("/metrics/report")
    def metrics_report() -> dict[str, object]:
        _, encounters = build_encounters(count=120)
        workflow_results = [run_lab_summary(store, "pat-000000")]
        samples = measure_workflow_latency(
            lambda: run_lab_summary(store, "pat-000000"), repeats=20
        )
        report = build_report(
            guideline_index,
            workflow_results,
            encounters=len(encounters),
            observations=corpus_statistics(encounters)["observations"],
            guidelines=len(load_guidelines()),
            latency_samples=samples,
        )
        return {
            "task": report.task,
            "citation": report.citation,
            "latency": report.latency,
            "token_cost": report.token_cost,
        }

    return app


app = create_app()
