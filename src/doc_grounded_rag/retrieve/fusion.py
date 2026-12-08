from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from doc_grounded_rag.contracts.retrieval import (
    FusionDiagnostics,
    RetrievalCandidate,
    RetrievalQuery,
    RetrieverSource,
    ScoreProvenance,
)
from doc_grounded_rag.errors import RetrievalError


@dataclass(frozen=True)
class RRFFusion:
    """Combine complete channel top-k results from the same query and snapshot.

    Channel order is reconstructed from raw scores, with chunk_id breaking ties.
    Each distinct chunk contributes once per channel: 1 / (rrf_k + channel_rank).
    """

    rrf_k: int

    def __post_init__(self) -> None:
        if self.rrf_k < 1:
            raise ValueError("rrf_k must be at least 1")

    def fuse(
        self,
        query: RetrievalQuery,
        *,
        dense_candidates: Sequence[RetrievalCandidate],
        keyword_candidates: Sequence[RetrievalCandidate],
        limit: int,
    ) -> tuple[RetrievalCandidate, ...]:
        """Return at most limit candidates, preserving evidence and raw scores."""
        if limit < 1:
            raise RetrievalError(
                stage="fusion",
                query_id=query.query_id,
                message="limit must be greater than zero",
                hint="Set rerank_candidate_count to a positive value.",
            )

        try:
            dense = _rank_channel(dense_candidates, RetrieverSource.DENSE)
            keyword = _rank_channel(keyword_candidates, RetrieverSource.KEYWORD)
            fused: list[tuple[float, RetrievalCandidate]] = []
            for chunk_id in sorted(dense.keys() | keyword.keys()):
                dense_hit = dense.get(chunk_id)
                keyword_hit = keyword.get(chunk_id)
                dense_candidate = dense_hit[1] if dense_hit is not None else None
                keyword_candidate = keyword_hit[1] if keyword_hit is not None else None
                if (
                    dense_candidate is not None
                    and keyword_candidate is not None
                    and dense_candidate.chunk != keyword_candidate.chunk
                ):
                    raise ValueError(
                        f"conflicting chunk content or metadata for {chunk_id!r}"
                    )

                candidate = (
                    dense_candidate
                    if dense_candidate is not None
                    else keyword_candidate
                )
                assert candidate is not None
                dense_rank = dense_hit[0] if dense_hit is not None else None
                keyword_rank = keyword_hit[0] if keyword_hit is not None else None
                score = sum(
                    1.0 / (self.rrf_k + rank)
                    for rank in (dense_rank, keyword_rank)
                    if rank is not None
                )
                sources = candidate.sources
                if keyword_candidate is not None:
                    sources = sources | keyword_candidate.sources
                fused.append(
                    (
                        score,
                        RetrievalCandidate(
                            chunk=candidate.chunk,
                            scores=ScoreProvenance(
                                dense_score=(
                                    dense_candidate.scores.dense_score
                                    if dense_candidate is not None
                                    else None
                                ),
                                keyword_score=(
                                    keyword_candidate.scores.keyword_score
                                    if keyword_candidate is not None
                                    else None
                                ),
                                fusion_score=score,
                            ),
                            sources=sources,
                            keyword_diagnostics=(
                                keyword_candidate.keyword_diagnostics
                                if keyword_candidate is not None
                                else None
                            ),
                            fusion_diagnostics=FusionDiagnostics(
                                rrf_k=self.rrf_k,
                                dense_rank=dense_rank,
                                keyword_rank=keyword_rank,
                            ),
                        ),
                    )
                )
            fused.sort(key=lambda entry: (-entry[0], entry[1].chunk.chunk_id))
            return tuple(
                replace(candidate, rank=rank)
                for rank, (_, candidate) in enumerate(fused[:limit], start=1)
            )
        except ValueError as exc:
            raise RetrievalError(
                stage="fusion",
                query_id=query.query_id,
                message=str(exc),
                hint=(
                    "Pass complete, unfused channel results from the same query "
                    "and chunk snapshot."
                ),
            ) from exc


def _rank_channel(
    candidates: Sequence[RetrievalCandidate],
    source: RetrieverSource,
) -> dict[str, tuple[int, RetrievalCandidate]]:
    unique: dict[str, RetrievalCandidate] = {}
    scores: dict[str, float] = {}
    for candidate in candidates:
        if candidate.sources != frozenset({source}):
            raise ValueError(
                f"{source.value} channel requires {source.value}-only candidates"
            )
        if (
            candidate.scores.fusion_score is not None
            or candidate.scores.rerank_score is not None
        ):
            raise ValueError("channel results must not already be fused or reranked")
        # Generic rank may belong to another ordering; use channel scores for RRF.
        canonical = replace(candidate, rank=None)
        chunk_id = candidate.chunk.chunk_id
        previous = unique.get(chunk_id)
        if previous is not None and previous != canonical:
            raise ValueError(
                f"conflicting duplicate in {source.value} channel for {chunk_id!r}"
            )
        unique[chunk_id] = canonical
        score = (
            candidate.scores.dense_score
            if source == RetrieverSource.DENSE
            else candidate.scores.keyword_score
        )
        assert (
            score is not None
        )  # Guaranteed by RetrievalCandidate's source validation.
        scores[chunk_id] = score

    ordered_ids = sorted(unique, key=lambda chunk_id: (-scores[chunk_id], chunk_id))
    ranked: dict[str, tuple[int, RetrievalCandidate]] = {}
    for rank, chunk_id in enumerate(ordered_ids, start=1):
        candidate = unique[chunk_id]
        diagnostics = candidate.keyword_diagnostics
        if diagnostics is not None and diagnostics.source_rank != rank:
            raise ValueError(
                f"keyword source_rank disagrees with score ordering for {chunk_id!r}"
            )
        ranked[chunk_id] = (rank, candidate)
    return ranked
