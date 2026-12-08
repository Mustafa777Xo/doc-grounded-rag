from __future__ import annotations

import io
import json
import logging
import uuid
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from doc_grounded_rag.contracts.chunk import Chunk
from doc_grounded_rag.contracts.retrieval import RetrievalCandidate, RetrievalQuery
from doc_grounded_rag.generate.interfaces import NoOpGenerator
from doc_grounded_rag.index.interfaces import NoOpIndexer
from doc_grounded_rag.ingest.interfaces import NoOpIngestor
from doc_grounded_rag.logging import StageError, get_logger
from doc_grounded_rag.pipeline.orchestrator import (
    NoOpPipeline,
    documents_to_noop_chunks,
)
from doc_grounded_rag.rerank.interfaces import NoOpReranker
from doc_grounded_rag.retrieve.interfaces import NoOpRetriever, Retriever

RetrieverFactory = Callable[[Sequence[Chunk]], Retriever]


def _parse_json_lines(buffer: io.StringIO) -> list[dict[str, object]]:
    return [json.loads(line) for line in buffer.getvalue().splitlines() if line.strip()]


def _build_pipeline(
    *,
    retriever_factory: RetrieverFactory = NoOpRetriever,
    logger: logging.Logger | None = None,
) -> NoOpPipeline:
    return NoOpPipeline(
        ingestor=NoOpIngestor(),
        indexer=NoOpIndexer(),
        retriever_factory=retriever_factory,
        reranker=NoOpReranker(),
        generator=NoOpGenerator(),
        correlation_id_factory=lambda: "test-correlation-id",
        logger=logger
        if logger is not None
        else get_logger(name=f"doc_grounded_rag.pipeline.test.{uuid.uuid4().hex}"),
    )


def test_documents_to_noop_chunks_preserves_traceability() -> None:
    documents = NoOpIngestor().ingest((Path("b.pdf"), Path("a.pdf")))
    chunks = documents_to_noop_chunks(documents)
    assert tuple(chunk.chunk_id for chunk in chunks) == (
        "doc-0-chunk-0",
        "doc-1-chunk-0",
    )
    assert tuple(chunk.source_file for chunk in chunks) == ("a.pdf", "b.pdf")
    assert all(chunk.page == 0 for chunk in chunks)
    assert all(chunk.char_start == 0 for chunk in chunks)
    assert tuple(chunk.char_end for chunk in chunks) == tuple(
        len(chunk.text) for chunk in chunks
    )


def test_noop_pipeline_runs_from_mock_input_to_mock_cited_answer() -> None:
    pipeline = _build_pipeline()
    answer = pipeline.run(
        question="What does the mock document say?",
        sources=(Path("mock-company-handbook.pdf"),),
    )
    assert answer.grounded is True
    assert answer.citations
    assert answer.citations[0].source_file == "mock-company-handbook.pdf"
    assert "No-op grounded answer" in answer.answer_text


def test_noop_pipeline_constructs_a_normalized_retrieval_query() -> None:
    queries: list[RetrievalQuery] = []

    class RecordingRetriever(NoOpRetriever):
        def retrieve(
            self, query: RetrievalQuery, limit: int = 5
        ) -> tuple[RetrievalCandidate, ...]:
            queries.append(query)
            return super().retrieve(query, limit=limit)

    pipeline = _build_pipeline(retriever_factory=RecordingRetriever)

    pipeline.run(
        question="  WHAT\tDoes the POLICY Say?  ",
        sources=(Path("mock-company-handbook.pdf"),),
    )

    assert len(queries) == 1
    assert queries[0].original_text == "  WHAT\tDoes the POLICY Say?  "
    assert queries[0].normalized_text == "what does the policy say?"


def test_noop_pipeline_logs_each_stage_start_finish_and_duration() -> None:
    stream = io.StringIO()
    logger = get_logger(
        name=f"doc_grounded_rag.pipeline.test.{uuid.uuid4().hex}", stream=stream
    )
    pipeline = _build_pipeline(logger=logger)
    pipeline.run(
        question="What does the mock document say?",
        sources=(Path("mock-company-handbook.pdf"),),
    )
    logs = _parse_json_lines(stream)
    stages = ("ingest", "chunk", "index", "retrieve", "rerank", "generate")
    for stage in stages:
        assert any(
            entry["event"] == "stage_start" and entry["stage"] == stage
            for entry in logs
        )
        finish_logs = [
            entry
            for entry in logs
            if entry["event"] == "stage_finish" and entry["stage"] == stage
        ]
        assert len(finish_logs) == 1
        assert isinstance(finish_logs[0]["duration_ms"], int)


class FailingRetriever:
    def __init__(self, _: Sequence[Chunk]) -> None:
        return None

    def retrieve(
        self, query: RetrievalQuery, limit: int = 5
    ) -> tuple[RetrievalCandidate, ...]:
        _ = query
        _ = limit
        raise RuntimeError("mock retrieval failed")


def test_noop_pipeline_bubbles_stage_failures_with_context() -> None:
    pipeline = _build_pipeline(retriever_factory=FailingRetriever)
    with pytest.raises(StageError, match="stage=retrieve") as exc_info:
        pipeline.run(
            question="What does the mock document say?",
            sources=(Path("mock-company-handbook.pdf"),),
        )
    assert "mock retrieval failed" in str(exc_info.value)
    assert exc_info.value.correlation_id == "test-correlation-id"
