from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Literal

from doc_grounded_rag.contracts.chunk import Chunk

RETRIEVAL_QUERY_SCHEMA_VERSION = "retrieval_query.v1"
RETRIEVAL_CANDIDATE_SCHEMA_VERSION = "retrieval_candidate.v4"


class RetrieverSource(StrEnum):
    DENSE = "dense"
    KEYWORD = "keyword"


class RetrievalMode(StrEnum):
    DENSE = "dense"
    KEYWORD = "keyword"
    HYBRID = "hybrid"
    HYBRID_RERANK = "hybrid_rerank"


@dataclass(frozen=True)
class QueryFilters:
    doc_ids: frozenset[str] = frozenset()
    source_files: frozenset[str] = frozenset()
    pages: frozenset[int] = frozenset()

    def __post_init__(self) -> None:
        if any(not doc_id for doc_id in self.doc_ids):
            raise ValueError("doc_ids cannot contain empty values")
        if any(not source_file for source_file in self.source_files):
            raise ValueError("source_files cannot contain empty values")
        if any(page < 0 for page in self.pages):
            raise ValueError("pages cannot contain negative values")

    def to_dict(self) -> dict[str, object]:
        return {
            "doc_ids": sorted(self.doc_ids),
            "source_files": sorted(self.source_files),
            "pages": sorted(self.pages),
        }


@dataclass(frozen=True)
class RetrievalQuery:
    query_id: str
    original_text: str
    normalized_text: str
    filters: QueryFilters = field(default_factory=QueryFilters)

    def __post_init__(self) -> None:
        if not self.query_id:
            raise ValueError("query_id cannot be empty")
        if not self.original_text.strip():
            raise ValueError("original_text cannot be blank")
        if not self.normalized_text.strip():
            raise ValueError("normalized_text cannot be blank")

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": RETRIEVAL_QUERY_SCHEMA_VERSION,
            "query_id": self.query_id,
            "original_text": self.original_text,
            "normalized_text": self.normalized_text,
            "filters": self.filters.to_dict(),
        }

    def to_json(self) -> str:
        return _to_canonical_json(self.to_dict())


@dataclass(frozen=True)
class ScoreProvenance:
    dense_score: float | None = None
    keyword_score: float | None = None
    fusion_score: float | None = None
    rerank_score: float | None = None

    def __post_init__(self) -> None:
        scores = {
            "dense_score": self.dense_score,
            "keyword_score": self.keyword_score,
            "fusion_score": self.fusion_score,
            "rerank_score": self.rerank_score,
        }
        for name, score in scores.items():
            if score is not None and not math.isfinite(score):
                raise ValueError(f"{name} must be finite")
        if self.dense_score is None and self.keyword_score is None:
            raise ValueError("at least one retriever score is required")

    def to_dict(self) -> dict[str, object]:
        return {
            "dense_score": self.dense_score,
            "keyword_score": self.keyword_score,
            "fusion_score": self.fusion_score,
            "rerank_score": self.rerank_score,
        }


@dataclass(frozen=True)
class KeywordDiagnostics:
    source_rank: int
    matched_terms: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.source_rank < 1:
            raise ValueError("source_rank must be at least 1")
        if not self.matched_terms:
            raise ValueError("matched_terms cannot be empty")
        if any(not term for term in self.matched_terms):
            raise ValueError("matched_terms cannot contain empty values")
        if self.matched_terms != tuple(sorted(set(self.matched_terms))):
            raise ValueError("matched_terms must be sorted and unique")

    def to_dict(self) -> dict[str, object]:
        return {
            "source_rank": self.source_rank,
            "matched_terms": list(self.matched_terms),
        }


@dataclass(frozen=True)
class FusionDiagnostics:
    rrf_k: int
    dense_rank: int | None = None
    keyword_rank: int | None = None

    def __post_init__(self) -> None:
        if self.rrf_k < 1:
            raise ValueError("rrf_k must be at least 1")
        if self.dense_rank is None and self.keyword_rank is None:
            raise ValueError("at least one channel rank is required")
        for name, rank in (
            ("dense_rank", self.dense_rank),
            ("keyword_rank", self.keyword_rank),
        ):
            if rank is not None and rank < 1:
                raise ValueError(f"{name} must be at least 1")

    def to_dict(self) -> dict[str, object]:
        return {
            "rrf_k": self.rrf_k,
            "dense_rank": self.dense_rank,
            "keyword_rank": self.keyword_rank,
        }


@dataclass(frozen=True)
class RerankDiagnostics:
    model_name: str
    model_revision: str
    max_sequence_length: int
    duration_ms: float
    status: Literal["scored", "fallback"]
    input_tokens: int | None = None
    fallback_reason: str | None = None

    def __post_init__(self) -> None:
        if not self.model_name or not self.model_revision:
            raise ValueError("reranker model identity cannot be empty")
        if self.max_sequence_length < 1:
            raise ValueError("max_sequence_length must be positive")
        if not math.isfinite(self.duration_ms) or self.duration_ms < 0:
            raise ValueError("duration_ms must be finite and non-negative")
        if self.status == "scored":
            if self.input_tokens is None or self.input_tokens < 1:
                raise ValueError("scored diagnostics require positive input_tokens")
            if self.fallback_reason is not None:
                raise ValueError("scored diagnostics cannot have a fallback_reason")
        elif self.status == "fallback":
            if not self.fallback_reason or self.input_tokens is not None:
                raise ValueError("fallback requires a reason and unknown input_tokens")
        else:
            raise ValueError("invalid rerank status")

    def to_dict(self) -> dict[str, object]:
        return {
            "model_name": self.model_name,
            "model_revision": self.model_revision,
            "max_sequence_length": self.max_sequence_length,
            "duration_ms": self.duration_ms,
            "status": self.status,
            "input_tokens": self.input_tokens,
            "truncated": (
                self.input_tokens > self.max_sequence_length
                if self.input_tokens is not None
                else None
            ),
            "fallback_reason": self.fallback_reason,
        }


@dataclass(frozen=True)
class RetrievalCandidate:
    chunk: Chunk
    scores: ScoreProvenance
    sources: frozenset[RetrieverSource]
    keyword_diagnostics: KeywordDiagnostics | None = None
    rank: int | None = None
    fusion_diagnostics: FusionDiagnostics | None = None
    rerank_diagnostics: RerankDiagnostics | None = None

    def __post_init__(self) -> None:
        if not self.sources:
            raise ValueError("sources cannot be empty")
        has_dense_source = RetrieverSource.DENSE in self.sources
        has_keyword_source = RetrieverSource.KEYWORD in self.sources
        if has_dense_source != (self.scores.dense_score is not None):
            raise ValueError("dense source and dense_score must be present together")
        if has_keyword_source != (self.scores.keyword_score is not None):
            raise ValueError(
                "keyword source and keyword_score must be present together"
            )
        if has_keyword_source != (self.keyword_diagnostics is not None):
            raise ValueError(
                "keyword source and keyword_diagnostics must be present together"
            )
        if self.rank is not None and self.rank < 1:
            raise ValueError("rank must be at least 1")
        if self.fusion_diagnostics is not None:
            if self.scores.fusion_score is None:
                raise ValueError("fusion_diagnostics requires fusion_score")
            if has_dense_source != (self.fusion_diagnostics.dense_rank is not None):
                raise ValueError("dense source and dense_rank must be present together")
            if has_keyword_source != (self.fusion_diagnostics.keyword_rank is not None):
                raise ValueError(
                    "keyword source and keyword_rank must be present together"
                )
            if (
                self.keyword_diagnostics is not None
                and self.keyword_diagnostics.source_rank
                != self.fusion_diagnostics.keyword_rank
            ):
                raise ValueError("keyword source_rank must match fusion keyword_rank")
        if self.rerank_diagnostics is not None:
            if (self.rerank_diagnostics.status == "scored") != (
                self.scores.rerank_score is not None
            ):
                raise ValueError("rerank status must agree with rerank_score")
            if self.scores.fusion_score is None:
                raise ValueError("rerank diagnostics require fusion_score")

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": RETRIEVAL_CANDIDATE_SCHEMA_VERSION,
            "chunk": self.chunk.to_dict(),
            "scores": self.scores.to_dict(),
            "sources": sorted(source.value for source in self.sources),
            "keyword_diagnostics": (
                self.keyword_diagnostics.to_dict()
                if self.keyword_diagnostics is not None
                else None
            ),
            "rank": self.rank,
            "fusion_diagnostics": (
                self.fusion_diagnostics.to_dict()
                if self.fusion_diagnostics is not None
                else None
            ),
            "rerank_diagnostics": (
                self.rerank_diagnostics.to_dict()
                if self.rerank_diagnostics is not None
                else None
            ),
        }

    def to_json(self) -> str:
        return _to_canonical_json(self.to_dict())


def _to_canonical_json(payload: dict[str, object]) -> str:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
