from __future__ import annotations

import json
from dataclasses import replace
from itertools import permutations
from pathlib import Path

import pytest

from doc_grounded_rag.contracts import (
    Chunk,
    FusionDiagnostics,
    KeywordDiagnostics,
    RetrievalCandidate,
    RetrievalQuery,
    RetrieverSource,
    ScoreProvenance,
)
from doc_grounded_rag.embed import EmbeddingService, HashEmbeddingProvider
from doc_grounded_rag.errors import RetrievalError
from doc_grounded_rag.index import SemanticIndexReader, SQLiteVectorStore
from doc_grounded_rag.pipeline.embed_index_pipeline import build_embed_index_pipeline
from doc_grounded_rag.rerank.interfaces import NoOpReranker
from doc_grounded_rag.retrieve import BM25KeywordRetriever, QueryNormalizer, RRFFusion
from doc_grounded_rag.storage import ChunkRecord


def _query() -> RetrievalQuery:
    return QueryNormalizer().normalize(query_id="fusion-test", original_text="policy")


def _chunk(chunk_id: str) -> Chunk:
    text = f"policy evidence {chunk_id}"
    return Chunk(
        chunk_id=chunk_id,
        doc_id="handbook",
        source_file="policy.pdf",
        page=2,
        chunk_index=3,
        char_start=10,
        char_end=10 + len(text),
        text=text,
    )


def _dense(chunk_id: str, score: float) -> RetrievalCandidate:
    return RetrievalCandidate(
        chunk=_chunk(chunk_id),
        scores=ScoreProvenance(dense_score=score),
        sources=frozenset({RetrieverSource.DENSE}),
    )


def _keyword(chunk_id: str, score: float, rank: int) -> RetrievalCandidate:
    return RetrievalCandidate(
        chunk=_chunk(chunk_id),
        scores=ScoreProvenance(keyword_score=score),
        sources=frozenset({RetrieverSource.KEYWORD}),
        rank=rank,
        keyword_diagnostics=KeywordDiagnostics(
            source_rank=rank, matched_terms=("policy",)
        ),
    )


@pytest.mark.parametrize(
    ("dense_ids", "keyword_ids", "rrf_k", "expected"),
    [
        ((), (), 60, ()),
        (("a", "b"), (), 60, (("a", 1 / 61), ("b", 1 / 62))),
        ((), ("b", "a"), 60, (("b", 1 / 61), ("a", 1 / 62))),
        (("a",), ("b",), 60, (("a", 1 / 61), ("b", 1 / 61))),
        (
            ("a", "b"),
            ("b", "c"),
            60,
            (("b", 1 / 62 + 1 / 61), ("a", 1 / 61), ("c", 1 / 62)),
        ),
        (("a", "b"), ("b", "a"), 1, (("a", 1 / 2 + 1 / 3), ("b", 1 / 2 + 1 / 3))),
    ],
)
def test_fusion_math(
    dense_ids: tuple[str, ...],
    keyword_ids: tuple[str, ...],
    rrf_k: int,
    expected: tuple[tuple[str, float], ...],
) -> None:
    dense = tuple(
        _dense(chunk_id, -float(index)) for index, chunk_id in enumerate(dense_ids)
    )
    keyword = tuple(
        _keyword(chunk_id, 100.0 - index, index + 1)
        for index, chunk_id in enumerate(keyword_ids)
    )
    results = RRFFusion(rrf_k=rrf_k).fuse(
        _query(),
        dense_candidates=dense,
        keyword_candidates=keyword,
        limit=10,
    )
    assert tuple(candidate.chunk.chunk_id for candidate in results) == tuple(
        x[0] for x in expected
    )
    assert tuple(
        candidate.scores.fusion_score for candidate in results
    ) == pytest.approx(tuple(x[1] for x in expected))
    assert tuple(candidate.rank for candidate in results) == tuple(
        range(1, len(expected) + 1)
    )


def test_all_input_permutations_produce_identical_serialized_results() -> None:
    dense = (_dense("b", 0.8), _dense("a", 0.8), _dense("c", -0.2))
    keyword = (_keyword("c", 2.0, 1), _keyword("a", 1.0, 2), _keyword("b", 1.0, 3))
    serialized = set()
    for dense_order in permutations(dense):
        for keyword_order in permutations(keyword):
            results = RRFFusion(rrf_k=60).fuse(
                _query(),
                dense_candidates=dense_order,
                keyword_candidates=keyword_order,
                limit=3,
            )
            serialized.add(tuple(candidate.to_json() for candidate in results))
    assert len(serialized) == 1


def test_budget_applies_after_fusion_and_preserves_provenance() -> None:
    dense = (_dense("a", 0.9), _dense("b", 0.8))
    keyword = (_keyword("c", 20.0, 1), _keyword("b", 2.0, 2))
    (result,) = RRFFusion(rrf_k=60).fuse(
        _query(),
        dense_candidates=dense,
        keyword_candidates=keyword,
        limit=1,
    )
    assert result.chunk is dense[1].chunk
    assert result.scores == ScoreProvenance(
        dense_score=0.8, keyword_score=2.0, fusion_score=2 / 62
    )
    assert result.sources == frozenset({RetrieverSource.DENSE, RetrieverSource.KEYWORD})
    assert result.keyword_diagnostics is keyword[1].keyword_diagnostics
    assert result.fusion_diagnostics == FusionDiagnostics(
        rrf_k=60, dense_rank=2, keyword_rank=2
    )
    payload = json.loads(result.to_json())
    assert payload["schema_version"] == "retrieval_candidate.v4"
    assert payload["fusion_diagnostics"] == {
        "rrf_k": 60,
        "dense_rank": 2,
        "keyword_rank": 2,
    }
    assert payload["chunk"] == dense[1].chunk.to_dict()
    assert dense[1].rank is None
    assert keyword[1].rank == 2
    assert dense[1].scores.fusion_score is None
    # Later reranking changes the display rank but keeps original channel ranks.
    reranked = NoOpReranker().rerank(_query(), (result,))[0]
    assert reranked.fusion_diagnostics == result.fusion_diagnostics
    assert reranked.keyword_diagnostics == result.keyword_diagnostics


def test_exact_duplicates_contribute_once_per_channel() -> None:
    a, b = _dense("a", 0.9), _dense("b", 0.1)
    keyword = _keyword("a", 1.0, 1)
    fusion = RRFFusion(rrf_k=60)
    baseline = fusion.fuse(
        _query(), dense_candidates=(a, b), keyword_candidates=(keyword,), limit=5
    )
    repeated = fusion.fuse(
        _query(),
        dense_candidates=(a, b, replace(a, rank=99)),
        keyword_candidates=(keyword, keyword),
        limit=5,
    )
    assert repeated == baseline


def test_raw_score_scaling_does_not_change_fusion_scores_or_order() -> None:
    dense = (_dense("a", -0.1), _dense("b", -0.9))
    keyword = (_keyword("b", 1.0, 1), _keyword("c", 0.01, 2))
    scaled = tuple(
        replace(
            candidate,
            scores=ScoreProvenance(
                keyword_score=score,
            ),
        )
        for candidate, score in zip(keyword, (10000.0, 100.0), strict=True)
    )
    fusion = RRFFusion(rrf_k=60)
    original = fusion.fuse(
        _query(), dense_candidates=dense, keyword_candidates=keyword, limit=3
    )
    result = fusion.fuse(
        _query(), dense_candidates=dense, keyword_candidates=scaled, limit=3
    )
    assert [(c.chunk.chunk_id, c.scores.fusion_score) for c in result] == [
        (c.chunk.chunk_id, c.scores.fusion_score) for c in original
    ]


@pytest.mark.parametrize("limit", [0, -1])
def test_invalid_limit_is_a_query_scoped_fusion_error(limit: int) -> None:
    with pytest.raises(RetrievalError, match="limit") as exc_info:
        RRFFusion(rrf_k=60).fuse(
            _query(), dense_candidates=(), keyword_candidates=(), limit=limit
        )
    assert exc_info.value.stage == "fusion"
    assert exc_info.value.query_id == "fusion-test"


@pytest.mark.parametrize("rrf_k", [0, -1])
def test_invalid_rrf_constant_is_rejected(rrf_k: int) -> None:
    with pytest.raises(ValueError, match="rrf_k"):
        RRFFusion(rrf_k=rrf_k)


@pytest.mark.parametrize("change", ["text", "metadata", "score", "diagnostics"])
def test_conflicting_duplicates_fail_instead_of_choosing_input_order(
    change: str,
) -> None:
    candidate = _keyword("a", 1.0, 1)
    if change == "text":
        conflict = replace(
            candidate, chunk=replace(candidate.chunk, text=candidate.chunk.text.upper())
        )
    elif change == "metadata":
        conflict = replace(candidate, chunk=replace(candidate.chunk, page=8))
    elif change == "score":
        conflict = replace(candidate, scores=ScoreProvenance(keyword_score=2.0))
    else:
        conflict = replace(
            candidate,
            keyword_diagnostics=KeywordDiagnostics(
                source_rank=1,
                matched_terms=("evidence",),
            ),
        )
    for candidates in ((candidate, conflict), (conflict, candidate)):
        with pytest.raises(RetrievalError, match="conflicting duplicate") as exc_info:
            RRFFusion(rrf_k=60).fuse(
                _query(),
                dense_candidates=(),
                keyword_candidates=candidates,
                limit=3,
            )
        assert exc_info.value.stage == "fusion"
        assert exc_info.value.query_id == "fusion-test"
        assert isinstance(exc_info.value.__cause__, ValueError)


def test_cross_channel_metadata_mismatch_is_not_silently_merged() -> None:
    keyword = _keyword("a", 1.0, 1)
    keyword = replace(keyword, chunk=replace(keyword.chunk, source_file="stale.pdf"))
    with pytest.raises(RetrievalError, match="conflicting chunk content or metadata"):
        RRFFusion(rrf_k=60).fuse(
            _query(),
            dense_candidates=(_dense("a", 1.0),),
            keyword_candidates=(keyword,),
            limit=1,
        )


@pytest.mark.parametrize("score_stage", ["fusion", "rerank"])
def test_rejects_already_processed_candidates(score_stage: str) -> None:
    scores = (
        ScoreProvenance(dense_score=1.0, fusion_score=0.1)
        if score_stage == "fusion"
        else ScoreProvenance(dense_score=1.0, rerank_score=0.1)
    )
    candidate = replace(_dense("a", 1.0), scores=scores)
    with pytest.raises(RetrievalError, match="already be fused or reranked"):
        RRFFusion(rrf_k=60).fuse(
            _query(),
            dense_candidates=(candidate,),
            keyword_candidates=(),
            limit=1,
        )


def test_wrong_channel_is_rejected() -> None:
    with pytest.raises(RetrievalError, match="dense-only"):
        RRFFusion(rrf_k=60).fuse(
            _query(),
            dense_candidates=(_keyword("a", 1.0, 1),),
            keyword_candidates=(),
            limit=1,
        )


def test_incomplete_keyword_result_list_is_rejected() -> None:
    with pytest.raises(RetrievalError, match="source_rank disagrees"):
        RRFFusion(rrf_k=60).fuse(
            _query(),
            dense_candidates=(),
            keyword_candidates=(_keyword("a", 1.0, 2),),
            limit=1,
        )


@pytest.mark.parametrize(
    ("rrf_k", "dense_rank", "keyword_rank", "message"),
    [
        (0, 1, None, "rrf_k"),
        (60, None, None, "channel rank"),
        (60, 0, None, "dense_rank"),
        (60, None, 0, "keyword_rank"),
    ],
)
def test_fusion_diagnostics_reject_invalid_ranks(
    rrf_k: int,
    dense_rank: int | None,
    keyword_rank: int | None,
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        FusionDiagnostics(rrf_k=rrf_k, dense_rank=dense_rank, keyword_rank=keyword_rank)


def test_candidate_rejects_inconsistent_fusion_diagnostics() -> None:
    dense = _dense("a", 1.0)
    with pytest.raises(ValueError, match="requires fusion_score"):
        replace(dense, fusion_diagnostics=FusionDiagnostics(rrf_k=60, dense_rank=1))
    dense = replace(dense, scores=ScoreProvenance(dense_score=1.0, fusion_score=1 / 61))
    with pytest.raises(ValueError, match="dense source and dense_rank"):
        replace(dense, fusion_diagnostics=FusionDiagnostics(rrf_k=60, keyword_rank=1))
    with pytest.raises(ValueError, match="keyword source and keyword_rank"):
        replace(
            dense,
            fusion_diagnostics=FusionDiagnostics(
                rrf_k=60, dense_rank=1, keyword_rank=1
            ),
        )
    keyword = replace(
        _keyword("a", 1.0, 1),
        scores=ScoreProvenance(keyword_score=1.0, fusion_score=1 / 62),
    )
    with pytest.raises(ValueError, match="source_rank must match"):
        replace(keyword, fusion_diagnostics=FusionDiagnostics(rrf_k=60, keyword_rank=2))


def test_fusion_accepts_sqlite_dense_and_real_bm25_results_offline(
    tmp_path: Path,
) -> None:
    chunks = (_chunk("a"), _chunk("b"))
    chunk_path = tmp_path / "chunks.jsonl"
    chunk_path.write_text(
        "".join(ChunkRecord.from_chunk(chunk).to_json_line() for chunk in chunks),
        encoding="utf-8",
    )
    index_path = tmp_path / "index.sqlite"
    provider = HashEmbeddingProvider(dim=8)
    build_embed_index_pipeline(
        index_path=index_path, collection_name="fusion", provider=provider
    ).run(chunk_path)
    dense = SemanticIndexReader(
        store=SQLiteVectorStore(index_path, collection_name="fusion"),
        embedding_service=EmbeddingService(provider=provider),
    ).retrieve(_query(), limit=2)
    keyword = BM25KeywordRetriever(chunks).retrieve(_query(), limit=2)
    results = RRFFusion(rrf_k=60).fuse(
        _query(),
        dense_candidates=dense,
        keyword_candidates=keyword,
        limit=2,
    )
    assert len(results) == 2
    assert {c.chunk for c in results} == set(chunks)
    for candidate in results:
        assert candidate.sources == frozenset(
            {RetrieverSource.DENSE, RetrieverSource.KEYWORD}
        )
        assert candidate.fusion_diagnostics is not None
        assert candidate.scores.fusion_score is not None
