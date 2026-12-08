from __future__ import annotations

import logging
import re
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import replace

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts import (
    RerankDiagnostics,
    RetrievalCandidate,
    RetrievalQuery,
)
from doc_grounded_rag.errors import RerankingError
from doc_grounded_rag.logging import get_logger
from doc_grounded_rag.rerank.cross_encoder import (
    LocalCrossEncoderScorer,
    PairScore,
    PairScorer,
    RerankerUnavailableError,
)


class CrossEncoderReranker:
    """Rerank fused evidence, with explicit model-unavailable fallback."""

    def __init__(
        self,
        settings: Settings,
        *,
        scorer_factory: Callable[[], PairScorer] | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self._model_name = settings.reranker_model
        self._model_revision = settings.reranker_model_revision
        self._max_length = settings.reranker_max_sequence_length
        self._preserve_shared_first = settings.reranker_preserve_shared_first
        self._batch_size = settings.reranker_batch_size
        self._fallback = settings.reranker_fallback_on_unavailable
        self._aliases = {
            phrase.casefold(): replacement
            for phrase, replacement in settings.reranker_query_aliases.items()
        }
        phrases = sorted(self._aliases, key=len, reverse=True)
        self._alias_pattern = (
            re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, phrases)) + r")(?!\w)")
            if phrases
            else None
        )
        self._factory = (
            scorer_factory
            if scorer_factory is not None
            else (
                lambda: LocalCrossEncoderScorer(
                    model_name=self._model_name,
                    model_revision=self._model_revision,
                    max_sequence_length=self._max_length,
                )
            )
        )
        self._scorer: PairScorer | None = None
        self._logger = (
            logger
            if logger is not None
            else get_logger(name="doc_grounded_rag.rerank", stream=sys.stderr)
        )

    def rerank(
        self,
        query: RetrievalQuery,
        candidates: Sequence[RetrievalCandidate],
        limit: int | None = None,
    ) -> tuple[RetrievalCandidate, ...]:
        started = time.perf_counter()
        ordered = tuple(candidates)
        batch_count = 0
        fallback_reason: str | None = None
        try:
            if limit is not None and limit < 1:
                raise ValueError("limit must be positive")
            if len({c.chunk.chunk_id for c in ordered}) != len(ordered):
                raise ValueError("reranking requires unique chunk IDs")
            if any(c.scores.fusion_score is None for c in ordered):
                raise ValueError("reranking requires fused candidates")
            if any(
                c.scores.rerank_score is not None or c.rerank_diagnostics is not None
                for c in ordered
            ):
                raise ValueError("candidates must not already be reranked")
            scored: list[tuple[RetrievalCandidate, PairScore]] = []
            if ordered:
                try:
                    if self._scorer is None:
                        self._scorer = self._factory()
                    scoring_query = query.normalized_text
                    if self._alias_pattern is not None:
                        scoring_query = self._alias_pattern.sub(
                            lambda match: self._aliases[match[0]], scoring_query
                        )
                    for offset in range(0, len(ordered), self._batch_size):
                        batch = ordered[offset : offset + self._batch_size]
                        pairs = tuple((scoring_query, c.chunk.text) for c in batch)
                        scores = self._scorer.score(pairs)
                        batch_count += 1
                        if len(scores) != len(batch):
                            raise ValueError(
                                "scorer output count does not match candidate batch"
                            )
                        scored.extend(zip(batch, scores, strict=True))
                except RerankerUnavailableError as exc:
                    if not self._fallback:
                        raise
                    fallback_reason = str(exc)
                    self._scorer = None
            elapsed = (time.perf_counter() - started) * 1000
            if fallback_reason is not None:
                # Discard every partial score; never mix reranked and fused ordering.
                ordered = tuple(
                    sorted(
                        ordered,
                        key=lambda c: (
                            -_fusion_score(c),
                            c.chunk.chunk_id,
                        ),
                    )
                )
                diagnostics = self._diagnostics(elapsed, None, fallback_reason)
                result = tuple(
                    replace(c, rank=rank, rerank_diagnostics=diagnostics)
                    for rank, c in enumerate(ordered[:limit], start=1)
                )
            else:
                scored.sort(key=lambda item: (-item[1].score, item[0].chunk.chunk_id))
                if self._preserve_shared_first:
                    for i, (candidate, _) in enumerate(scored):
                        ranks = candidate.fusion_diagnostics
                        if ranks and ranks.dense_rank == ranks.keyword_rank == 1:
                            scored.insert(0, scored.pop(i))
                            break
                result = tuple(
                    replace(
                        c,
                        scores=replace(c.scores, rerank_score=score.score),
                        rank=rank,
                        rerank_diagnostics=self._diagnostics(
                            elapsed, score.input_tokens, None
                        ),
                    )
                    for rank, (c, score) in enumerate(scored[:limit], start=1)
                )
            self._logger.log(
                logging.WARNING if fallback_reason is not None else logging.INFO,
                "Reranker unavailable; using fused ordering"
                if fallback_reason is not None
                else "Reranking completed",
                extra={
                    "event": "rerank_fallback"
                    if fallback_reason is not None
                    else "rerank_complete",
                    "stage": "reranking",
                    "query_id": query.query_id,
                    "duration_ms": elapsed,
                    "model_name": self._model_name,
                    "model_revision": self._model_revision,
                    "candidate_count": len(ordered),
                    "result_count": len(result),
                    "batch_count": batch_count,
                    "truncated_count": (
                        None
                        if fallback_reason
                        else sum(
                            score.input_tokens > self._max_length for _, score in scored
                        )
                    ),
                    "fallback_reason": fallback_reason,
                },
            )
            return result
        except Exception as exc:
            error = RerankingError(
                query_id=query.query_id,
                message=str(exc),
                hint="Check fused inputs, cached model, and scorer output.",
            )
            self._logger.error(
                "Reranking failed",
                extra={
                    "event": "rerank_error",
                    "stage": "reranking",
                    "query_id": query.query_id,
                    "error_message": str(error),
                    "error_type": type(exc).__name__,
                },
            )
            raise error from exc

    def _diagnostics(
        self,
        elapsed: float,
        input_tokens: int | None,
        reason: str | None,
    ) -> RerankDiagnostics:
        return RerankDiagnostics(
            model_name=self._model_name,
            model_revision=self._model_revision,
            max_sequence_length=self._max_length,
            duration_ms=elapsed,
            status="fallback" if reason is not None else "scored",
            input_tokens=input_tokens,
            fallback_reason=reason,
        )


def _fusion_score(candidate: RetrievalCandidate) -> float:
    assert candidate.scores.fusion_score is not None
    return candidate.scores.fusion_score
