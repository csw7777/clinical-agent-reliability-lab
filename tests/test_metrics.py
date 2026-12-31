"""W09 metric computation tests."""

from __future__ import annotations

import pytest

from clinical_lab.encounters import build_encounters
from clinical_lab.guidelines import load_guidelines
from clinical_lab.metrics import (
    TimingSample,
    build_report,
    compute_citation_metrics,
    compute_latency_metrics,
    compute_task_metrics,
    compute_token_cost_metrics,
    measure_workflow_latency,
)
from clinical_lab.retrieval import GuidelineIndex
from clinical_lab.seed import build_seed
from clinical_lab.store import Store
from clinical_lab.workflows import run_lab_summary


@pytest.fixture()
def index() -> GuidelineIndex:
    idx = GuidelineIndex()
    for plan in load_guidelines():
        idx.add(plan.id, plan.title, plan.source, plan.body)
    return idx


@pytest.fixture()
def store(tmp_path) -> Store:
    store = Store(tmp_path / "metrics.db")
    data = build_seed(patients=2)
    for patient in data["patients"]:
        store.add_patient(patient)
    for observation in data["observations"]:
        store.add_observation(observation)
    return store


def test_citation_metrics_complete(index):
    metrics = compute_citation_metrics(index)
    assert metrics["queries"] == 7
    assert 0.0 <= metrics["citation_accuracy"] <= 1.0
    assert metrics["unsupported_claims"] == 0.0


def test_task_metrics_success_rate(store):
    results = [
        run_lab_summary(store, "pat-000000"),
        run_lab_summary(store, "pat-999999"),
    ]
    metrics = compute_task_metrics(results)
    assert metrics["runs"] == 2
    assert metrics["success_rate"] == 0.5
    assert metrics["failure_rate"] == 0.5


def test_latency_metrics_percentiles():
    samples = [TimingSample("w", i / 1000) for i in range(1, 101)]
    metrics = compute_latency_metrics(samples)
    assert metrics["samples"] == 100
    assert metrics["p50_ms"] <= metrics["p95_ms"]
    assert metrics["mean_ms"] > 0


def test_latency_metrics_empty():
    metrics = compute_latency_metrics([])
    assert metrics["samples"] == 0
    assert metrics["p95_ms"] == 0.0


def test_token_cost_metrics_deterministic():
    first = compute_token_cost_metrics(120, 511, 8)
    second = compute_token_cost_metrics(120, 511, 8)
    assert first == second
    assert first["estimated_prompt_tokens"] > 0


def test_measure_workflow_latency_returns_samples(store):
    samples = measure_workflow_latency(
        lambda: run_lab_summary(store, "pat-000000"), repeats=5
    )
    assert len(samples) == 5
    assert all(s.seconds >= 0 for s in samples)


def test_build_report_assembles_all_sections(index, store):
    _, encounters = build_encounters(seed=11, count=30)
    results = [run_lab_summary(store, "pat-000000")]
    samples = measure_workflow_latency(
        lambda: run_lab_summary(store, "pat-000000"), repeats=5
    )
    report = build_report(
        index, results, encounters=30, observations=100, guidelines=8,
        latency_samples=samples,
    )
    assert report.task["runs"] == 1
    assert report.citation["queries"] == 7
    assert report.latency["samples"] == 5
    assert report.token_cost["encounters"] == 30
