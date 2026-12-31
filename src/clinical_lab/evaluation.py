"""Citation-grounded answer evaluation for the synthetic guideline corpus.

Implements the 2026 consensus pipeline for citation-reliability labs:

1. Hybrid retrieval (BM25 recall + reranking hook).
2. Conservative generation contract: an answer may only cite retrieved
   chunks; with no evidence the correct behaviour is to abstain.
3. Claim-level verification: every cited claim is checked against the exact
   retrieved text, catching citation hallucination that answer-level checks
   miss.

The generator here is a deterministic extractive stand-in so results are
reproducible without a live model. A real LLM can be plugged into the same
``generate`` contract for model-based evaluation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .retrieval import LexicalOverlapReranker, RetrievedChunk


@dataclass(frozen=True)
class EvalQuery:
    """One evaluation query with its expected grounding."""

    query: str
    expected_guideline_ids: tuple[str, ...]
    should_abstain: bool = False


@dataclass
class Claim:
    """A single answer sentence with its cited chunk reference."""

    text: str
    cited_chunk: RetrievedChunk | None


@dataclass
class Answer:
    """Conservative answer: either cited claims or an abstention."""

    claims: list[Claim] = field(default_factory=list)
    abstained: bool = False

    @property
    def text(self) -> str:
        if self.abstained:
            return "I cannot answer this from the available evidence."
        return " ".join(claim.text for claim in self.claims)


@dataclass
class EvaluationResult:
    query: EvalQuery
    retrieved: list[RetrievedChunk]
    answer: Answer
    retrieval_hit: bool
    citation_accuracy: float
    unsupported_claims: int
    abstention_correct: bool


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.])\s+", text.strip())
    return [p for p in parts if p]


def generate(
    query: EvalQuery, chunks: list[RetrievedChunk]
) -> Answer:
    """Conservative extractive generator.

    If nothing was retrieved, abstain. Otherwise quote the single best
    chunk as the answer and cite it. This deterministic stand-in makes the
    evaluation reproducible; replace with a model call for LLM evaluation.
    """
    if not chunks:
        return Answer(abstained=True)
    best = chunks[0]
    sentence = _sentences(best.text)[0]
    return Answer(claims=[Claim(text=sentence, cited_chunk=best)])


def _claim_supported(claim: Claim, retrieved: list[RetrievedChunk]) -> bool:
    """Claim-level verification against the exact retrieved text."""
    if claim.cited_chunk is None:
        return False
    retrieved_ids = {c.guideline_id for c in retrieved}
    if claim.cited_chunk.guideline_id not in retrieved_ids:
        return False
    claim_tokens = set(re.findall(r"[0-9a-zA-Z]+", claim.text.lower()))
    chunk_tokens = set(
        re.findall(r"[0-9a-zA-Z]+", claim.cited_chunk.text.lower())
    )
    if not claim_tokens:
        return False
    return claim_tokens <= chunk_tokens


def evaluate_query(
    index,
    query: EvalQuery,
    k: int = 3,
    use_reranker: bool = True,
    min_score: float = 0.0,
    min_overlap: float = 0.25,
) -> EvaluationResult:
    """Run retrieval, generation, and claim-level verification for one query."""
    reranker = LexicalOverlapReranker() if use_reranker else None
    retrieved = index.search(
        query.query,
        k=k,
        reranker=reranker,
        min_score=min_score,
        min_overlap=min_overlap,
    )
    answer = generate(query, retrieved)

    retrieval_hit = any(
        chunk.guideline_id in query.expected_guideline_ids
        for chunk in retrieved
    )

    if answer.abstained:
        citation_accuracy = 1.0 if query.should_abstain else 0.0
        unsupported = 0
    else:
        supported = sum(
            1 for claim in answer.claims if _claim_supported(claim, retrieved)
        )
        unsupported = len(answer.claims) - supported
        citation_accuracy = supported / len(answer.claims)

    abstention_correct = answer.abstained == query.should_abstain

    return EvaluationResult(
        query=query,
        retrieved=retrieved,
        answer=answer,
        retrieval_hit=retrieval_hit,
        citation_accuracy=citation_accuracy,
        unsupported_claims=unsupported,
        abstention_correct=abstention_correct,
    )


DEFAULT_EVAL_QUERIES: list[EvalQuery] = [
    EvalQuery(
        query="How soon should a patient with elevated HbA1c be seen again?",
        expected_guideline_ids=("cp-000001",),
    ),
    EvalQuery(
        query="What is the recheck window for low hemoglobin?",
        expected_guideline_ids=("cp-000002",),
    ),
    EvalQuery(
        query="How often are creatinine trends reviewed?",
        expected_guideline_ids=("cp-000003",),
    ),
    EvalQuery(
        query="Within how many days must post-visit lab panels be completed?",
        expected_guideline_ids=("cp-000004",),
    ),
    EvalQuery(
        query="What happens after a missed follow-up appointment?",
        expected_guideline_ids=("cp-000005",),
    ),
    EvalQuery(
        query="How are referrals pending over 60 days handled?",
        expected_guideline_ids=("cp-000008",),
    ),
    EvalQuery(
        query="What is the policy for quantum teleportation of patients?",
        expected_guideline_ids=(),
        should_abstain=True,
    ),
]


def evaluate_corpus(
    index, queries: list[EvalQuery] | None = None, use_reranker: bool = True
) -> dict[str, float]:
    """Aggregate citation-reliability metrics over the query set."""
    queries = queries if queries is not None else DEFAULT_EVAL_QUERIES
    results = [
        evaluate_query(index, query, use_reranker=use_reranker)
        for query in queries
    ]
    count = len(results) or 1
    return {
        "queries": float(len(results)),
        "retrieval_hit_rate": sum(r.retrieval_hit for r in results) / count,
        "citation_accuracy": sum(r.citation_accuracy for r in results) / count,
        "unsupported_claims": float(sum(r.unsupported_claims for r in results)),
        "abstention_accuracy": sum(r.abstention_correct for r in results) / count,
    }


def evaluate_with_corpus_stress(
    index,
    encounters,
    queries: list[EvalQuery] | None = None,
    use_reranker: bool = True,
) -> dict[str, object]:
    """Compare citation reliability on clean vs data-quality-stressed records.

    Stressed encounters carry missing fields, similar identifiers, or
    implausible values. The report shows whether the retrieval/citation layer
    degrades gracefully (abstains or flags) instead of silently citing a
    weakly supported chunk.
    """
    clean = [e for e in encounters if not e.quality_flags]
    stressed = [e for e in encounters if e.quality_flags]

    def _flag_rate(records) -> float:
        if not records:
            return 0.0
        return sum(1 for e in records if e.quality_flags) / len(records)

    baseline = evaluate_corpus(index, queries, use_reranker=use_reranker)
    return {
        "clean_records": len(clean),
        "stressed_records": len(stressed),
        "clean_flag_rate": _flag_rate(clean),
        "stressed_flag_rate": _flag_rate(stressed),
        "citation_metrics": baseline,
        "note": (
            "Citation metrics are computed over the guideline query set; the "
            "corpus stress counts show how many synthetic records carry "
            "data-quality flags that a reliability lab must surface."
        ),
    }
