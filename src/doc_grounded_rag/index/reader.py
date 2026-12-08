from __future__ import annotations

from dataclasses import dataclass, field

from doc_grounded_rag.contracts.chunk import Chunk
from doc_grounded_rag.contracts.retrieval import (
    RetrievalCandidate,
    RetrievalQuery,
    RetrieverSource,
    ScoreProvenance,
)
from doc_grounded_rag.embed import (
    EmbeddingRequest,
    EmbeddingService,
    EmbeddingServiceError,
)
from doc_grounded_rag.errors import RetrievalError
from doc_grounded_rag.index.sync import ContentHasher
from doc_grounded_rag.index.vector_store import (
    VectorQueryResult,
    VectorSearch,
    VectorStoreError,
)
from doc_grounded_rag.retrieve.filters import matches_query_filters


@dataclass(frozen=True)
class SemanticIndexReader:
    store: VectorSearch
    embedding_service: EmbeddingService
    hasher: ContentHasher = field(default_factory=ContentHasher)

    def retrieve(
        self, query: RetrievalQuery, limit: int = 5
    ) -> tuple[RetrievalCandidate, ...]:
        if limit <= 0:
            raise RetrievalError(
                stage="dense",
                query_id=query.query_id,
                message="limit must be greater than zero",
                hint="Set dense_top_k to a positive value.",
            )

        try:
            query_hash = self.hasher.hash_text(query.normalized_text)
            embedding = self.embedding_service.embed_one(
                EmbeddingRequest(
                    chunk_id=query.query_id,
                    text=query.normalized_text,
                    content_hash=query_hash,
                )
            )
        except (EmbeddingServiceError, ValueError) as exc:
            raise RetrievalError(
                stage="dense",
                query_id=query.query_id,
                message=str(exc),
                hint="Verify the embedding model and normalized query text.",
            ) from exc

        try:
            hits = self.store.query(
                embedding.vector,
                limit=limit,
                filters=query.filters,
            )
        except VectorStoreError as exc:
            raise RetrievalError(
                stage="dense",
                query_id=query.query_id,
                message=str(exc),
                hint="Verify the vector index path, collection, and schema.",
            ) from exc

        try:
            eligible_hits = (
                hit
                for hit in hits
                if matches_query_filters(hit.row.metadata, query.filters)
            )
            ordered_hits = sorted(
                eligible_hits,
                key=lambda hit: (-hit.score, hit.row.metadata.chunk_id),
            )[:limit]
            return tuple(_to_retrieval_result(hit) for hit in ordered_hits)
        except ValueError as exc:
            raise RetrievalError(
                stage="dense",
                query_id=query.query_id,
                message=f"invalid dense retrieval result: {exc}",
                hint="Verify stored vectors, scores, and candidate metadata.",
            ) from exc


def _to_retrieval_result(hit: VectorQueryResult) -> RetrievalCandidate:
    metadata = hit.row.metadata
    return RetrievalCandidate(
        chunk=Chunk(
            chunk_id=metadata.chunk_id,
            doc_id=metadata.doc_id,
            source_file=metadata.source_file,
            page=metadata.page,
            chunk_index=metadata.chunk_index,
            char_start=metadata.char_start,
            char_end=metadata.char_end,
            text=metadata.text,
        ),
        scores=ScoreProvenance(dense_score=hit.score),
        sources=frozenset({RetrieverSource.DENSE}),
    )
