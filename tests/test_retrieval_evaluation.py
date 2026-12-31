"""Retrieval and citation-evaluation tests on the synthetic corpus."""

from __future__ import annotations

import pytest

from clinical_lab.encounters import build_encounters
from clinical_lab.evaluation import (
    DEFAULT_EVAL_QUERIES,
    Claim,
    EvalQuery,
    _claim_supported,
    evaluate_corpus,
    evaluate_query,
    evaluate_with_corpus_stress,
    generate,
)
from clinical_lab.guidelines import load_guidelines
from clinical_lab.retrieval import (
    GuidelineIndex,
    LexicalOverlapReranker,
    RetrievedChunk,
    chunk_text,
)


@pytest.fixture()
def index() -> GuidelineIndex:
    idx = GuidelineIndex()
    for plan in load_guidelines():
        idx.add(plan.id, plan.title, plan.source, plan.body)
    return idx


def test_chunking_is_bounded_and_overlapping():
    chunks = chunk_text("x" * 1200)
    assert all(len(c) <= 512 for c in chunks)
    assert len(chunks) >= 3


def test_bm25_finds_exact_term(index):
    results = index.search_bm25("HbA1c", k=3)
    assert results
    assert results[0].guideline_id == "cp-000001"


def test_bm25_no_match_returns_empty(index):
    assert index.search_bm25("quantum teleportation", k=3) == []


def test_reranker_promotes_overlap(index):
    query = "hemoglobin recheck window"
    before = index.search(query, k=3, reranker=None)
    after = index.search(query, k=3, reranker=LexicalOverlapReranker())
    assert before and after
    assert after[0].score >= before[0].score


def test_generator_abstains_without_evidence(index):
    answer = generate(EvalQuery("nothing", ()), [])
    assert answer.abstained


def test_claim_supported_requires_exact_text(index):
    chunk = index.search_bm25("HbA1c", k=1)[0]
    good = Claim(text=chunk.text.split(".")[0] + ".", cited_chunk=chunk)
    assert _claim_supported(good, [chunk])
    hallucinated = Claim(
        text="Patients should receive autonomous insulin dosing.",
        cited_chunk=chunk,
    )
    assert not _claim_supported(hallucinated, [chunk])


def test_claim_unsupported_when_not_retrieved(index):
    chunk = index.search_bm25("HbA1c", k=1)[0]
    claim = Claim(text=chunk.text.split(".")[0] + ".", cited_chunk=chunk)
    other = RetrievedChunk(
        guideline_id="cp-999999",
        title="Other",
        source="Synthetic",
        chunk_index=0,
        text="Unrelated synthetic text.",
        score=0.0,
        retrieval="bm25",
    )
    assert not _claim_supported(claim, [other])


def test_default_queries_are_grounded(index):
    for query in DEFAULT_EVAL_QUERIES:
        result = evaluate_query(index, query)
        if query.should_abstain:
            assert result.abstention_correct
        else:
            assert result.retrieval_hit, query.query


def test_corpus_metrics_are_complete(index):
    metrics = evaluate_corpus(index)
    assert metrics["queries"] == float(len(DEFAULT_EVAL_QUERIES))
    assert 0.0 <= metrics["citation_accuracy"] <= 1.0
    assert metrics["unsupported_claims"] == 0.0
    assert metrics["retrieval_hit_rate"] > 0.5


def test_guidelines_are_synthetic():
    for plan in load_guidelines():
        assert plan.source.startswith("Synthetic")
        assert "Synthetic" in plan.body


def test_corpus_stress_report_separates_clean_and_stressed(index):
    _, encounters = build_encounters(seed=5, count=60)
    report = evaluate_with_corpus_stress(index, encounters)
    assert report["clean_records"] + report["stressed_records"] == 60
    assert report["stressed_flag_rate"] == 1.0
    assert report["clean_flag_rate"] == 0.0
    assert report["citation_metrics"]["unsupported_claims"] == 0.0
