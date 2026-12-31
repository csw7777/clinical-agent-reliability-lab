"""Citation correctness label set for the synthetic guideline corpus.

Each label pairs an evaluation query with the guideline(s) that actually
support a correct answer, plus the guideline(s) that must NOT be cited for a
wrong answer. This is the ground truth used to score citation accuracy and to
catch citation hallucination.

All content is synthetic.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CitationLabel:
    """Ground-truth citation label for one query."""

    query: str
    supporting_guideline_ids: tuple[str, ...]
    forbidden_guideline_ids: tuple[str, ...] = ()
    should_abstain: bool = False


CITATION_LABELS: list[CitationLabel] = [
    CitationLabel(
        query="How soon should a patient with elevated HbA1c be seen again?",
        supporting_guideline_ids=("cp-000001",),
        forbidden_guideline_ids=("cp-000002", "cp-000005"),
    ),
    CitationLabel(
        query="What is the recheck window for low hemoglobin?",
        supporting_guideline_ids=("cp-000002",),
        forbidden_guideline_ids=("cp-000001",),
    ),
    CitationLabel(
        query="How often are creatinine trends reviewed?",
        supporting_guideline_ids=("cp-000003",),
    ),
    CitationLabel(
        query="Within how many days must post-visit lab panels be completed?",
        supporting_guideline_ids=("cp-000004",),
    ),
    CitationLabel(
        query="What happens after a missed follow-up appointment?",
        supporting_guideline_ids=("cp-000005",),
        forbidden_guideline_ids=("cp-000008",),
    ),
    CitationLabel(
        query="How are referrals pending over 60 days handled?",
        supporting_guideline_ids=("cp-000008",),
    ),
    CitationLabel(
        query="What is the policy for quantum teleportation of patients?",
        supporting_guideline_ids=(),
        should_abstain=True,
    ),
]


def score_citation(label: CitationLabel, cited_guideline_ids: tuple[str, ...]) -> dict[str, object]:
    """Score one answer's citations against its ground-truth label.

    Returns whether the answer cited a supporting guideline, cited a forbidden
    guideline (citation hallucination), and whether an abstention was correct.
    """
    cited = set(cited_guideline_ids)
    supporting = set(label.supporting_guideline_ids)
    forbidden = set(label.forbidden_guideline_ids)

    if label.should_abstain:
        correct = not cited
        return {
            "correct": correct,
            "cited_supporting": False,
            "cited_forbidden": bool(cited & forbidden),
            "abstained_correctly": correct,
        }

    return {
        "correct": bool(cited & supporting),
        "cited_supporting": bool(cited & supporting),
        "cited_forbidden": bool(cited & forbidden),
        "abstained_correctly": False,
    }


def label_coverage(labels: list[CitationLabel] | None = None) -> dict[str, object]:
    """Summarize the label set for the evaluation report."""
    labels = labels if labels is not None else CITATION_LABELS
    return {
        "labels": len(labels),
        "abstain_labels": sum(1 for label in labels if label.should_abstain),
        "with_forbidden": sum(
            1 for label in labels if label.forbidden_guideline_ids
        ),
    }
