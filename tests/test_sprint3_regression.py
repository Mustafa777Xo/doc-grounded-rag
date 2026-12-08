from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from pathlib import Path
from unittest.mock import Mock

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts import QueryFilters
from doc_grounded_rag.embed import HashEmbeddingProvider
from doc_grounded_rag.generate import NoOpGenerator, build_grounded_prompt, pack_context
from doc_grounded_rag.pipeline.answer_service import answer_retrieval
from doc_grounded_rag.pipeline.embed_index_pipeline import (
    build_embed_index_pipeline,
    load_chunk_records,
)
from doc_grounded_rag.pipeline.ingest import IngestionPipeline
from doc_grounded_rag.pipeline.retrieval_service import RetrievalService
from doc_grounded_rag.rerank import CrossEncoderReranker
from doc_grounded_rag.rerank.cross_encoder import PairScore
from doc_grounded_rag.storage import JsonlChunkWriter


class ClaimsScorer:
    def score(self, pairs: Sequence[tuple[str, str]]) -> tuple[PairScore, ...]:
        assert all("claims" in query for query, _ in pairs)
        return tuple(
            PairScore(5.0 if "Claims" in text else -5.0, 20) for _, text in pairs
        )


def test_pdf_to_generation_handoff_preserves_evidence_and_empty_behavior(
    tmp_path: Path,
) -> None:
    logger = logging.Logger("sprint3-regression")
    artifact = tmp_path / "directory with spaces" / "chunks.jsonl"
    summary = IngestionPipeline(writer=JsonlChunkWriter(artifact), logger=logger).run(
        Path(__file__).parent / "fixtures/pdfs/sample_policy.pdf"
    )
    assert summary.succeeded
    chunks = load_chunk_records(artifact)
    settings = Settings(  # type: ignore[call-arg]
        docs_dir=tmp_path,
        vector_index_path=tmp_path / "index.sqlite",
        vector_collection_name="handoff",
        _env_file=None,
    )
    indexer = build_embed_index_pipeline(
        index_path=settings.vector_index_path,
        collection_name="handoff",
        provider=HashEmbeddingProvider(),
        logger=logger,
    )
    assert indexer.run(artifact).succeeded
    assert indexer.run(artifact).to_dict()["succeeded"]
    service = RetrievalService(
        settings,
        provider_factory=HashEmbeddingProvider,
        reranker=CrossEncoderReranker(
            settings, scorer_factory=ClaimsScorer, logger=logger
        ),
        logger=logger,
    )
    result = service.run(query_id="handoff", text="When are claims due?")
    wire = json.loads(result.to_json())
    assert wire["schema_version"] == "retrieval_result.v1" and wire["status"] == "ok"
    assert result.candidates[0].chunk.page == 1
    originals = {c.chunk_id: c for c in chunks}
    packed = pack_context(
        result.candidates,
        max_segments=2,
        token_budget=18,
        token_offsets=lambda text: [(i, i + 1) for i in range(len(text))],
    )
    assert packed.budget_limited and packed.token_count <= 18
    prompt = build_grounded_prompt(result.query, packed)
    assert json.loads(prompt.user)["evidence"] == [
        {"citation_id": s.citation.citation_id, "text": s.text} for s in packed.segments
    ]
    assert packed.segments[0].citation.chunk_id == result.candidates[0].chunk.chunk_id
    for segment in packed.segments:
        source = originals[segment.citation.chunk_id]
        assert segment.citation.char_start == source.char_start
        assert segment.citation.char_end == source.char_start + len(segment.text)
        assert source.text.startswith(segment.text)
    for candidate in result.candidates:
        assert candidate.chunk == originals[candidate.chunk.chunk_id]
        assert candidate.scores.rerank_score is not None
        assert candidate.rerank_diagnostics is not None
    # Exercise the existing Sprint 4 protocol without claiming grounded generation.
    answer = NoOpGenerator().generate(result.query, result.candidates)
    citation = answer.citations[0]
    top = result.candidates[0].chunk
    assert (
        citation.doc_id,
        citation.chunk_id,
        citation.char_start,
        citation.char_end,
    ) == (top.doc_id, top.chunk_id, top.char_start, top.char_end)
    assert answer.claims[0].citation_ids == (citation.citation_id,)
    assert (citation.source_file, citation.page, citation.chunk_index) == (
        result.candidates[0].chunk.source_file,
        1,
        result.candidates[0].chunk.chunk_index,
    )
    empty = service.run(
        query_id="empty",
        text="When are claims due?",
        filters=QueryFilters(pages=frozenset({999})),
    )
    assert empty.to_dict()["status"] == "empty"
    abstention = NoOpGenerator().generate(empty.query, empty.candidates)
    assert abstention.status == "insufficient_evidence"
    assert not abstention.grounded and not abstention.citations
    provider = Mock()
    provider.complete.return_value = '{"status":"insufficient_evidence","claims":[]}'
    strict = answer_retrieval(
        result,
        settings,
        provider=provider,
        offsets=lambda text: [(i, i + 1) for i in range(len(text))],
    )
    assert strict.context and strict.context.segments[0].citation.page == 1
    assert strict.reason == "model_abstained" and not strict.failed
    strict_empty = answer_retrieval(empty, settings, provider=provider)
    assert strict_empty.reason == "empty_context"
    provider.complete.assert_called_once()
