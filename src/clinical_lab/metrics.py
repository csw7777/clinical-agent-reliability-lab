"""W09 reliability metric computation over the synthetic corpus.

Freezes the metric definitions used in the evaluation report:

- task/tool metrics: workflow success and tool-call outcomes
- citation metrics: retrieval hit rate, citation accuracy, unsupported
  claims, abstention accuracy
- latency: P50/P95 of measured operation durations
- token cost: a deterministic proxy counted from recorded corpus size, since
  the lab runs without a live model; the shape is what a real report needs

All data is synthetic.
"""

from __future__ import annotations

import statistics
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from .evaluation import DEFAULT_EVAL_QUERIES, evaluate_query
from .retrieval import GuidelineIndex


@dataclass
class TimingSample:
    """One measured operation duration."""

    name: str
    seconds: float


@dataclass
class MetricReport:
    """Frozen metric report for one evaluation run."""

    task: dict[str, float]
    citation: dict[str, float]
    latency: dict[str, float]
    token_cost: dict[str, float]
    samples: list[TimingSample] = field(default_factory=list)


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(fraction * len(ordered)))
    return ordered[index]


def measure_workflow_latency(
    run: Callable[[], object], repeats: int = 20
) -> list[TimingSample]:
    """Time a deterministic workflow callable and return samples."""
    samples: list[TimingSample] = []
    for _ in range(repeats):
        start = time.perf_counter()
        run()
        samples.append(TimingSample(name="workflow", seconds=time.perf_counter() - start))
    return samples


def compute_task_metrics(results: list[object]) -> dict[str, float]:
    """Task-level success and tool-outcome metrics."""
    total = len(results) or 1
    ok = sum(1 for r in results if getattr(r, "ok", False))
    return {
        "runs": float(len(results)),
        "success_rate": ok / total,
        "failure_rate": (total - ok) / total,
    }


def compute_citation_metrics(index: GuidelineIndex) -> dict[str, float]:
    """Citation reliability metrics over the default query set."""
    results = [evaluate_query(index, query) for query in DEFAULT_EVAL_QUERIES]
    count = len(results) or 1
    return {
        "queries": float(len(results)),
        "retrieval_hit_rate": sum(r.retrieval_hit for r in results) / count,
        "citation_accuracy": sum(r.citation_accuracy for r in results) / count,
        "unsupported_claims": float(sum(r.unsupported_claims for r in results)),
        "abstention_accuracy": sum(r.abstention_correct for r in results) / count,
    }


def compute_latency_metrics(samples: list[TimingSample]) -> dict[str, float]:
    """P50/P95 latency in milliseconds."""
    values = [s.seconds * 1000 for s in samples]
    return {
        "samples": float(len(values)),
        "p50_ms": _percentile(values, 0.50),
        "p95_ms": _percentile(values, 0.95),
        "mean_ms": statistics.fmean(values) if values else 0.0,
    }


def compute_token_cost_metrics(
    encounters: int, observations: int, guidelines: int
) -> dict[str, float]:
    """Deterministic token-cost proxy from corpus size.

    Uses a fixed characters-per-token estimate so the report shape is stable
    and reproducible without a live model. A real report would replace this
    with actual usage accounting.
    """
    chars_per_token = 4
    corpus_chars = encounters * 200 + observations * 40 + guidelines * 300
    return {
        "estimated_prompt_tokens": corpus_chars / chars_per_token,
        "encounters": float(encounters),
        "observations": float(observations),
        "guidelines": float(guidelines),
    }


def build_report(
    index: GuidelineIndex,
    workflow_results: list[object],
    encounters: int,
    observations: int,
    guidelines: int,
    latency_samples: list[TimingSample] | None = None,
) -> MetricReport:
    """Assemble the frozen W09 metric report."""
    return MetricReport(
        task=compute_task_metrics(workflow_results),
        citation=compute_citation_metrics(index),
        latency=compute_latency_metrics(latency_samples or []),
        token_cost=compute_token_cost_metrics(
            encounters, observations, guidelines
        ),
        samples=latency_samples or [],
    )
