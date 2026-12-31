"""Citation label set tests."""

from __future__ import annotations

from clinical_lab.labels import (
    CITATION_LABELS,
    CitationLabel,
    label_coverage,
    score_citation,
)


def test_label_set_is_nontrivial():
    coverage = label_coverage()
    assert coverage["labels"] >= 5
    assert coverage["abstain_labels"] >= 1
    assert coverage["with_forbidden"] >= 2


def test_supporting_citation_scores_correct():
    label = CitationLabel("q", ("cp-000001",))
    result = score_citation(label, ("cp-000001",))
    assert result["correct"] is True
    assert result["cited_supporting"] is True
    assert result["cited_forbidden"] is False


def test_forbidden_citation_is_hallucination():
    label = CitationLabel("q", ("cp-000001",), forbidden_guideline_ids=("cp-000002",))
    result = score_citation(label, ("cp-000002",))
    assert result["correct"] is False
    assert result["cited_forbidden"] is True


def test_abstention_label_requires_no_citation():
    label = CitationLabel("q", (), should_abstain=True)
    assert score_citation(label, ())["correct"] is True
    assert score_citation(label, ("cp-000001",))["correct"] is False


def test_default_labels_are_synthetic_and_grounded():
    for label in CITATION_LABELS:
        if label.should_abstain:
            assert label.supporting_guideline_ids == ()
        else:
            assert label.supporting_guideline_ids
