from __future__ import annotations

import os
from pathlib import Path

import pytest

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts import (
    Chunk,
    RetrievalCandidate,
    RetrieverSource,
    ScoreProvenance,
)
from doc_grounded_rag.rerank import CrossEncoderReranker
from doc_grounded_rag.retrieve import QueryNormalizer, RRFFusion

pytestmark = pytest.mark.integration


def test_cached_cross_encoder_scores_pairs_stably_and_preserves_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if os.environ.get("RUN_LOCAL_MODEL_TESTS") != "1":
        pytest.skip(
            "set RUN_LOCAL_MODEL_TESTS=1 after prefetching pinned model weights"
        )
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")
    texts = (
        "A lunar eclipse happens when Earth blocks sunlight.",
        "Employees receive medical insurance through the company health plan.",
    )
    query = QueryNormalizer().normalize(
        query_id="model-test", original_text="What medical coverage do workers receive?"
    )
    dense = tuple(
        RetrievalCandidate(
            chunk=Chunk(
                chunk_id=str(i),
                doc_id="doc",
                source_file="policy.pdf",
                page=i,
                chunk_index=i,
                char_start=0,
                char_end=len(text),
                text=text,
            ),
            scores=ScoreProvenance(dense_score=1.0 - i * 0.1),
            sources=frozenset({RetrieverSource.DENSE}),
        )
        for i, text in enumerate(texts)
    )
    fused = RRFFusion(rrf_k=60).fuse(
        query, dense_candidates=dense, keyword_candidates=(), limit=2
    )
    outputs = []
    for batch_size in (1, 2):
        settings = Settings(
            docs_dir=Path("."),
            reranker_batch_size=batch_size,
            reranker_fallback_on_unavailable=False,
        )
        reranker = CrossEncoderReranker(settings)
        result = reranker.rerank(query, fused)
        repeated = reranker.rerank(query, fused)
        assert [c.chunk.chunk_id for c in result] == ["1", "0"]
        assert [c.scores.rerank_score for c in result] == pytest.approx(
            [c.scores.rerank_score for c in repeated]
        )
        assert result[0].chunk is fused[1].chunk
        assert result[0].rerank_diagnostics is not None
        assert result[0].rerank_diagnostics.status == "scored"
        outputs.append([c.scores.rerank_score for c in result])
    assert outputs[0] == pytest.approx(outputs[1], abs=1e-4)
