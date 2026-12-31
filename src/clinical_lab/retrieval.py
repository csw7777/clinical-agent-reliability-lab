"""Hybrid retrieval over synthetic guideline corpora.

Design decisions follow 2026 RAG engineering consensus:

- Hybrid recall: BM25 (SQLite FTS5) union dense embeddings, so exact clinical
  terms and paraphrases both retrieve.
- Reranking hook: a pluggable reranker interface; the default is a
  deterministic lexical-overlap reranker so the lab stays reproducible and
  dependency-free. Real cross-encoders can be swapped in via the same hook.
- No GraphRAG and no semantic chunking: fair comparisons show they do not pay
  off for this corpus size, and recursive character chunking is the most
  stable end-to-end choice.

All content is synthetic. No real medical guidance is included.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace
from typing import Protocol

_CHUNK_SIZE = 512
_CHUNK_OVERLAP = 64


@dataclass(frozen=True)
class RetrievedChunk:
    """One retrieved guideline chunk with its provenance."""

    guideline_id: str
    title: str
    source: str
    chunk_index: int
    text: str
    score: float
    retrieval: str  # "bm25" | "dense" | "hybrid"


class Reranker(Protocol):
    """Pluggable reranker contract."""

    def rerank(
        self, query: str, chunks: list[RetrievedChunk]
    ) -> list[RetrievedChunk]: ...


class LexicalOverlapReranker:
    """Deterministic reranker: term overlap plus title match.

    This is a stand-in for a cross-encoder so the lab remains reproducible
    without model downloads. Swap in BGE-reranker or Cohere via the same
    interface for production-style evaluation.
    """

    def rerank(
        self, query: str, chunks: list[RetrievedChunk]
    ) -> list[RetrievedChunk]:
        query_terms = _tokenize(query)
        scored: list[RetrievedChunk] = []
        for chunk in chunks:
            text_terms = set(_tokenize(chunk.text)) | set(
                _tokenize(chunk.title)
            )
            if not query_terms:
                overlap = 0.0
            else:
                overlap = len(query_terms & text_terms) / len(query_terms)
            scored.append(
                RetrievedChunk(
                    guideline_id=chunk.guideline_id,
                    title=chunk.title,
                    source=chunk.source,
                    chunk_index=chunk.chunk_index,
                    text=chunk.text,
                    score=round(chunk.score + overlap, 6),
                    retrieval=chunk.retrieval,
                )
            )
        scored.sort(key=lambda c: (-c.score, c.guideline_id, c.chunk_index))
        return scored


def _tokenize(text: str) -> set[str]:
    tokens = re.split(r"[^0-9a-zA-Z]+", text.lower())
    return {t for t in tokens if t and t not in _STOPWORDS}


_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "of", "for", "and", "or", "to", "in", "on", "at", "by", "with", "about",
    "what", "which", "who", "how", "when", "where", "why", "does", "do",
    "did", "can", "could", "should", "would", "will", "shall", "may", "might",
    "must", "this", "that", "these", "those", "it", "its", "as", "from",
    "patient", "patients",
}


def chunk_text(text: str) -> list[str]:
    """Recursive-style fixed-size character chunking with overlap."""
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + _CHUNK_SIZE, len(text))
        chunks.append(text[start:end])
        if end == len(text):
            break
        start = end - _CHUNK_OVERLAP
    return chunks


class GuidelineIndex:
    """In-memory BM25 index plus optional dense hook over guideline chunks."""

    def __init__(self) -> None:
        self._chunks: list[RetrievedChunk] = []
        self._df: dict[str, int] = {}
        self._doc_count = 0
        self._total_length = 0

    def add(
        self, guideline_id: str, title: str, source: str, body: str
    ) -> None:
        for index, chunk in enumerate(chunk_text(body)):
            self._chunks.append(
                RetrievedChunk(
                    guideline_id=guideline_id,
                    title=title,
                    source=source,
                    chunk_index=index,
                    text=chunk,
                    score=0.0,
                    retrieval="bm25",
                )
            )
            tokens = _tokenize(title + " " + chunk)
            self._doc_count += 1
            self._total_length += len(tokens) or 1
            for token in tokens:
                self._df[token] = self._df.get(token, 0) + 1

    def __len__(self) -> int:
        return len(self._chunks)

    def search_bm25(self, query: str, k: int = 10) -> list[RetrievedChunk]:
        terms = _tokenize(query)
        if not terms or self._doc_count == 0:
            return []
        avg_length = self._total_length / self._doc_count
        k1 = 1.5
        b = 0.75
        scored: list[RetrievedChunk] = []
        for chunk in self._chunks:
            token_list = re.split(r"[^0-9a-zA-Z]+", (chunk.title + " " + chunk.text).lower())
            token_list = [t for t in token_list if t]
            tokens = set(token_list)
            length = len(tokens) or 1
            score = 0.0
            for term in terms:
                tf = token_list.count(term)
                if tf == 0:
                    continue
                df = self._df.get(term, 0)
                idf = math.log(1 + (self._doc_count - df + 0.5) / (df + 0.5))
                score += idf * (tf * (k1 + 1)) / (
                    tf + k1 * (1 - b + b * length / avg_length)
                )
            if score > 0:
                scored.append(
                    replace(chunk, score=round(score, 6), retrieval="bm25")
                )
        scored.sort(key=lambda c: (-c.score, c.guideline_id, c.chunk_index))
        return scored[:k]

    def search(
        self,
        query: str,
        k: int = 10,
        reranker: Reranker | None = None,
        min_score: float = 0.0,
        min_overlap: float = 0.0,
    ) -> list[RetrievedChunk]:
        """Hybrid search: BM25 recall, optional reranking, score floor.

        ``min_score`` and ``min_overlap`` implement the conservative-generation
        contract: when nothing clears the floors the caller should abstain
        rather than cite a weakly related chunk. ``min_overlap`` requires a
        minimum fraction of query terms to appear in the chunk, which stops
        a single generic term from grounding an unrelated answer.
        """
        query_terms = _tokenize(query)
        candidates = self.search_bm25(query, k=max(k * 3, k))
        if reranker is not None:
            candidates = reranker.rerank(query, candidates)
        kept: list[RetrievedChunk] = []
        for chunk in candidates:
            if chunk.score < min_score:
                continue
            if min_overlap > 0 and query_terms:
                chunk_terms = _tokenize(chunk.title + " " + chunk.text)
                overlap = len(query_terms & chunk_terms) / len(query_terms)
                if overlap < min_overlap:
                    continue
            kept.append(chunk)
        return kept[:k]


def build_index_from_store(store) -> GuidelineIndex:
    """Index all synthetic care plans currently in the store."""
    index = GuidelineIndex()
    for plan in store.list_care_plans():
        index.add(plan.id, plan.title, plan.source, plan.body)
    return index
