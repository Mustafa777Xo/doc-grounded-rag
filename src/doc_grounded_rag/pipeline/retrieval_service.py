from __future__ import annotations

import logging
import sys
import time
from collections.abc import Callable
from typing import TypeVar

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts import (
    Chunk,
    QueryFilters,
    RetrievalCandidate,
    RetrievalResult,
)
from doc_grounded_rag.contracts.retrieval import RetrievalMode
from doc_grounded_rag.deadlines import bounded
from doc_grounded_rag.embed import (
    EmbeddingProvider,
    EmbeddingService,
    SentenceTransformerEmbeddingProvider,
)
from doc_grounded_rag.embed.sentence_transformer import DEFAULT_EMBEDDING_DIMENSION
from doc_grounded_rag.index import SemanticIndexReader, SQLiteVectorStore
from doc_grounded_rag.index.vector_store import (
    VectorIndexSnapshot,
    VectorStoreSchemaError,
)
from doc_grounded_rag.logging import StageError, get_logger
from doc_grounded_rag.rerank import CrossEncoderReranker, Reranker
from doc_grounded_rag.retrieve import BM25KeywordRetriever, QueryNormalizer, RRFFusion
from doc_grounded_rag.retrieve.filters import matches_query_filters

T = TypeVar("T")


class RetrievalService:
    """Orchestrate one query against one consistent, read-only index snapshot."""

    def __init__(
        self,
        settings: Settings,
        *,
        provider_factory: Callable[[], EmbeddingProvider] | None = None,
        reranker: Reranker | None = None,
        logger: logging.Logger | None = None,
        snapshot: VectorIndexSnapshot | None = None,
    ) -> None:
        self._settings = settings.model_copy(deep=True)
        self._provider_factory = provider_factory
        self._snapshot = snapshot
        self._logger = (
            logger
            if logger is not None
            else get_logger(name="doc_grounded_rag.retrieve", stream=sys.stderr)
        )
        self._reranker = (
            reranker
            if reranker is not None
            else CrossEncoderReranker(self._settings, logger=self._logger)
        )

    def run(
        self,
        *,
        query_id: str,
        text: str,
        filters: QueryFilters | None = None,
        mode: RetrievalMode = RetrievalMode.HYBRID_RERANK,
    ) -> RetrievalResult:
        mode = RetrievalMode(mode)
        settings = self._settings
        query = self._stage(
            "normalization",
            query_id,
            lambda: QueryNormalizer().normalize(
                query_id=query_id,
                original_text=text,
                filters=filters,
            ),
            lambda _: 1,
        )
        snapshot = self._stage(
            "index",
            query_id,
            lambda: (
                self._snapshot
                if self._snapshot is not None
                else SQLiteVectorStore(
                    settings.vector_index_path,
                    collection_name=settings.vector_collection_name,
                ).read_snapshot()
            ),
            lambda value: len(value.rows),
        )

        def retrieve_dense() -> tuple[RetrievalCandidate, ...]:
            # Check identity before inference, including for empty collections.
            if self._provider_factory is None and (
                snapshot.schema.model_name != settings.embedding_model
                or snapshot.schema.model_version != settings.embedding_model_revision
                or snapshot.schema.dim != DEFAULT_EMBEDDING_DIMENSION
            ):
                raise VectorStoreSchemaError(
                    "embedding model/revision/dimension mismatch; "
                    "reindex with the configured model"
                )
            if not any(
                matches_query_filters(row.metadata, query.filters)
                for row in snapshot.rows
            ):
                return ()
            provider = (
                self._provider_factory()
                if self._provider_factory is not None
                else SentenceTransformerEmbeddingProvider(
                    model_name=settings.embedding_model,
                    model_version=settings.embedding_model_revision,
                )
            )
            if (provider.model_name, provider.model_version, provider.dim) != (
                snapshot.schema.model_name,
                snapshot.schema.model_version,
                snapshot.schema.dim,
            ):
                raise VectorStoreSchemaError(
                    "embedding model/revision/dimension mismatch; "
                    "rebuild the collection"
                )
            return SemanticIndexReader(
                store=snapshot, embedding_service=EmbeddingService(provider=provider)
            ).retrieve(
                query,
                limit=settings.dense_top_k,
            )

        dense = (
            self._stage("dense", query_id, retrieve_dense, len)
            if mode != RetrievalMode.KEYWORD
            else ()
        )
        keyword = (
            self._stage(
                "keyword",
                query_id,
                lambda: BM25KeywordRetriever(
                    _chunks(snapshot),
                ).retrieve(query, limit=settings.keyword_top_k),
                len,
            )
            if mode != RetrievalMode.DENSE
            else ()
        )
        if mode == RetrievalMode.DENSE:
            selected = dense[: settings.final_result_count]
        elif mode == RetrievalMode.KEYWORD:
            selected = keyword[: settings.final_result_count]
        else:
            selected = self._stage(
                "fusion",
                query_id,
                lambda: RRFFusion(settings.fusion_rrf_k).fuse(
                    query,
                    dense_candidates=dense,
                    keyword_candidates=keyword,
                    limit=settings.rerank_candidate_count,
                ),
                len,
            )
        reranked = (
            self._stage(
                "reranking",
                query_id,
                lambda: (
                    self._reranker.rerank(
                        query,
                        selected,
                        limit=settings.final_result_count,
                    )
                    if selected
                    else ()
                ),
                len,
            )
            if mode == RetrievalMode.HYBRID_RERANK
            else selected[: settings.final_result_count]
        )
        return RetrievalResult(
            query=query,
            candidates=reranked,
            index_path=str(settings.vector_index_path),
            collection_name=settings.vector_collection_name,
            embedding_model=snapshot.schema.model_name,
            embedding_model_revision=snapshot.schema.model_version,
            embedding_dim=snapshot.schema.dim,
        )

    def _stage(
        self,
        name: str,
        query_id: str,
        action: Callable[[], T],
        count: Callable[[T], int],
    ) -> T:
        started = time.perf_counter()
        extra: dict[str, object] = {
            "stage": name,
            "query_id": query_id,
            "correlation_id": query_id,
            "profile": self._settings.profile,
        }
        self._logger.info(
            "Retrieval stage started", extra={**extra, "event": "stage_start"}
        )
        try:
            budgets = {
                "dense": self._settings.embedding_timeout_seconds,
                "reranking": self._settings.rerank_timeout_seconds,
            }
            budget = budgets.get(name, self._settings.retrieval_timeout_seconds)
            result = (
                bounded(name, budget, action)
                if name in ("index", "dense", "keyword", "reranking")
                else action()
            )
            if time.perf_counter() - started > budget:
                raise TimeoutError(f"{name} exceeded its {budget:g}s stage budget")
        except Exception as exc:
            self._logger.error(
                "Retrieval stage failed",
                extra={
                    **extra,
                    "event": "stage_error",
                    "error_type": type(exc).__name__,
                    "error_message": str(exc),
                    "duration_ms": (time.perf_counter() - started) * 1000,
                },
            )
            raise StageError(
                stage=name, correlation_id=query_id, message=str(exc)
            ) from exc
        self._logger.info(
            "Retrieval stage finished",
            extra={
                **extra,
                "event": "stage_finish",
                "duration_ms": (time.perf_counter() - started) * 1000,
                "candidate_count": count(result),
            },
        )
        return result


def _chunks(snapshot: VectorIndexSnapshot) -> tuple[Chunk, ...]:
    return tuple(
        Chunk(
            chunk_id=row.metadata.chunk_id,
            doc_id=row.metadata.doc_id,
            source_file=row.metadata.source_file,
            page=row.metadata.page,
            chunk_index=row.metadata.chunk_index,
            char_start=row.metadata.char_start,
            char_end=row.metadata.char_end,
            text=row.metadata.text,
        )
        for row in snapshot.rows
    )
