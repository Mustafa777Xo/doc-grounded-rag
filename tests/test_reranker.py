from __future__ import annotations

import io
import json
import logging
import math
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts import (
    Chunk,
    FusionDiagnostics,
    KeywordDiagnostics,
    RerankDiagnostics,
    RetrievalCandidate,
    RetrievalQuery,
    RetrieverSource,
    ScoreProvenance,
)
from doc_grounded_rag.errors import RerankingError
from doc_grounded_rag.logging import JsonFormatter
from doc_grounded_rag.rerank import CrossEncoderReranker, Reranker
from doc_grounded_rag.rerank.cross_encoder import (
    LocalCrossEncoderScorer,
    PairScore,
    RerankerUnavailableError,
)
from doc_grounded_rag.retrieve import QueryNormalizer, RRFFusion


def _settings(**kwargs: Any) -> Settings:
    return Settings(docs_dir=Path("."), _env_file=None, **kwargs)  # type: ignore[call-arg]


def _candidates() -> tuple[RetrievalCandidate, ...]:
    dense = tuple(
        RetrievalCandidate(
            chunk=Chunk(
                chunk_id=key,
                doc_id="doc",
                source_file="policy.pdf",
                page=2,
                chunk_index=index,
                char_start=10,
                char_end=10 + len(text),
                text=text,
            ),
            scores=ScoreProvenance(dense_score=1.0 - index * 0.1),
            sources=frozenset({RetrieverSource.DENSE}),
        )
        for index, (key, text) in enumerate(
            (("c", "irrelevant"), ("b", "benefits"), ("a", "claims"))
        )
    )
    return RRFFusion(rrf_k=60).fuse(
        _query(), dense_candidates=dense, keyword_candidates=(), limit=3
    )


def _query() -> RetrievalQuery:
    return QueryNormalizer().normalize(query_id="q-1", original_text="  BENEFITS? ")


class FakeScorer:
    def __init__(self) -> None:
        self.calls: list[tuple[tuple[str, str], ...]] = []

    def score(self, pairs: Sequence[tuple[str, str]]) -> tuple[PairScore, ...]:
        self.calls.append(tuple(pairs))
        return tuple(
            PairScore(
                {"benefits": 9.0, "claims": 2.0, "irrelevant": 2.0}[text],
                800 if text == "benefits" else 10,
            )
            for _, text in pairs
        )


@pytest.mark.parametrize(
    ("enabled", "keyword_rank", "expected"),
    [(True, 1, ["c", "b"]), (True, 2, ["b", "a"]), (False, 1, ["b", "a"])],
)
def test_shared_first_precedes_final_cutoff(
    enabled: bool, keyword_rank: int, expected: list[str]
) -> None:
    first, *rest = _candidates()
    joint = replace(
        first,
        scores=replace(first.scores, keyword_score=1.0),
        sources=frozenset({RetrieverSource.DENSE, RetrieverSource.KEYWORD}),
        keyword_diagnostics=KeywordDiagnostics(keyword_rank, ("benefits",)),
        fusion_diagnostics=FusionDiagnostics(
            60, dense_rank=1, keyword_rank=keyword_rank
        ),
    )
    service = CrossEncoderReranker(
        _settings(reranker_preserve_shared_first=enabled), scorer_factory=FakeScorer
    )
    result = service.rerank(_query(), [joint, *rest], limit=2)
    assert [c.chunk.chunk_id for c in result] == expected
    assert [c.rank for c in result] == [1, 2]
    if expected[0] == "c":
        assert result[0].scores.rerank_score == 2.0
        assert result[0].fusion_diagnostics == joint.fusion_diagnostics


@pytest.mark.parametrize("batch_size", [1, 2, 10])
def test_query_pairs_batch_order_scores_metadata_and_truncation(
    batch_size: int,
) -> None:
    scorer = FakeScorer()
    reranker: Reranker = CrossEncoderReranker(
        _settings(reranker_batch_size=batch_size),
        scorer_factory=lambda: scorer,
    )
    candidates = _candidates()
    result = reranker.rerank(_query(), candidates, limit=2)
    assert [c.chunk.chunk_id for c in result] == ["b", "a"]
    assert [c.rank for c in result] == [1, 2]
    assert [c.scores.rerank_score for c in result] == [9.0, 2.0]
    assert [p for batch in scorer.calls for p in batch] == [
        ("benefits?", c.chunk.text) for c in candidates
    ]
    assert all(len(batch) <= batch_size for batch in scorer.calls)
    assert (
        sum(len(batch) for batch in scorer.calls) == 3
    )  # limit is applied after scoring
    for candidate in result:
        original = next(
            c for c in candidates if c.chunk.chunk_id == candidate.chunk.chunk_id
        )
        assert candidate.chunk is original.chunk
        assert candidate.fusion_diagnostics == original.fusion_diagnostics
        assert candidate.scores.fusion_score == original.scores.fusion_score
        assert candidate.scores.dense_score == original.scores.dense_score
    payload = json.loads(result[0].to_json())
    assert payload["schema_version"] == "retrieval_candidate.v4"
    diagnostics = payload["rerank_diagnostics"]
    assert diagnostics["model_revision"] == _settings().reranker_model_revision
    assert diagnostics["status"] == "scored"
    assert diagnostics["truncated"] is True
    assert diagnostics["input_tokens"] == 800
    assert diagnostics["duration_ms"] >= 0
    assert all(c.scores.rerank_score is None for c in candidates)


def test_query_alias_is_literal_and_applies_only_to_the_scoring_query() -> None:
    scorer = FakeScorer()
    reranker = CrossEncoderReranker(
        _settings(reranker_query_aliases={"pays for": "covers the cost of"}),
        scorer_factory=lambda: scorer,
    )
    query = QueryNormalizer().normalize(
        query_id="q", original_text="Who pays for prepays for X?"
    )
    candidates = _candidates()
    reranker.rerank(query, candidates)
    assert scorer.calls[0][0] == (
        "who covers the cost of prepays for x?",
        candidates[0].chunk.text,
    )
    assert query.original_text == "Who pays for prepays for X?"


def test_model_is_loaded_once_and_empty_input_does_not_load() -> None:
    loads: list[int] = []

    def factory() -> FakeScorer:
        loads.append(1)
        return FakeScorer()

    reranker = CrossEncoderReranker(_settings(), scorer_factory=factory)
    assert reranker.rerank(_query(), ()) == ()
    assert not loads
    one = reranker.rerank(_query(), _candidates())
    two = reranker.rerank(_query(), tuple(reversed(_candidates())))
    assert [c.chunk.chunk_id for c in one] == [c.chunk.chunk_id for c in two]
    assert loads == [1]


def _logger() -> tuple[logging.Logger, io.StringIO]:
    stream = io.StringIO()
    logger = logging.Logger("test-rerank", level=logging.INFO)
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    return logger, stream


def _unavailable() -> FakeScorer:
    raise RerankerUnavailableError("cache unavailable; prefetch required")


def test_unavailable_fallback_is_visible_in_json_and_logs() -> None:
    logger, stream = _logger()
    reranker = CrossEncoderReranker(
        _settings(), scorer_factory=_unavailable, logger=logger
    )
    result = reranker.rerank(_query(), tuple(reversed(_candidates())), limit=2)
    assert [c.chunk.chunk_id for c in result] == ["c", "b"]
    assert all(c.scores.rerank_score is None for c in result)
    diagnostic = json.loads(result[0].to_json())["rerank_diagnostics"]
    assert diagnostic["status"] == "fallback"
    assert "prefetch" in diagnostic["fallback_reason"]
    assert diagnostic["truncated"] is None
    event = json.loads(stream.getvalue())
    assert event["event"] == "rerank_fallback"
    assert event["level"] == "WARNING"
    assert event["query_id"] == "q-1"
    assert event["candidate_count"] == 3
    assert event["result_count"] == 2
    assert "prefetch" in event["fallback_reason"]


def test_strict_mode_does_not_fallback() -> None:
    with pytest.raises(RerankingError, match="cache unavailable") as error:
        CrossEncoderReranker(
            _settings(reranker_fallback_on_unavailable=False),
            scorer_factory=_unavailable,
        ).rerank(_query(), _candidates())
    assert error.value.query_id == "q-1"
    assert isinstance(error.value.__cause__, RerankerUnavailableError)


@pytest.mark.parametrize("failure", ["nan", "count", "runtime"])
def test_scoring_failures_raise_instead_of_silent_fallback(failure: str) -> None:
    class BadScorer:
        def score(self, pairs: Sequence[tuple[str, str]]) -> tuple[PairScore, ...]:
            if failure == "nan":
                return (PairScore(math.nan, 10),)
            if failure == "count":
                return ()
            raise RuntimeError("scoring failed")

    logger, stream = _logger()
    with pytest.raises(RerankingError):
        CrossEncoderReranker(
            _settings(), scorer_factory=BadScorer, logger=logger
        ).rerank(_query(), _candidates())
    assert json.loads(stream.getvalue())["event"] == "rerank_error"


def test_partial_scoring_is_discarded_on_unavailable_fallback() -> None:
    class InterruptedScorer(FakeScorer):
        def score(self, pairs: Sequence[tuple[str, str]]) -> tuple[PairScore, ...]:
            if self.calls:
                raise RerankerUnavailableError("model became unavailable")
            return super().score(pairs)

    reranker = CrossEncoderReranker(
        _settings(reranker_batch_size=1), scorer_factory=InterruptedScorer
    )
    result = reranker.rerank(_query(), _candidates())
    assert [c.chunk.chunk_id for c in result] == ["c", "b", "a"]
    assert all(c.scores.rerank_score is None for c in result)


@pytest.mark.parametrize("problem", ["duplicate", "unfused", "reranked", "limit"])
def test_invalid_inputs_fail_before_loading_model(problem: str) -> None:
    candidates = _candidates()
    limit = 0 if problem == "limit" else 2
    if problem == "duplicate":
        candidates = (candidates[0], candidates[0])
    if problem == "unfused":
        candidates = (
            replace(
                candidates[0],
                scores=ScoreProvenance(dense_score=1.0),
                fusion_diagnostics=None,
            ),
        )
    if problem == "reranked":
        candidates = (
            replace(
                candidates[0], scores=replace(candidates[0].scores, rerank_score=3.0)
            ),
        )
    with pytest.raises(RerankingError) as error:
        CrossEncoderReranker(_settings(), scorer_factory=_unavailable).rerank(
            _query(), candidates, limit=limit
        )
    assert not isinstance(error.value.__cause__, RerankerUnavailableError)


class FakeModel:
    def __init__(self) -> None:
        self.tokenizer_calls: list[dict[str, Any]] = []
        self.predict_calls: list[dict[str, object]] = []

    def tokenizer(
        self, left: list[str], right: list[str], **kwargs: Any
    ) -> dict[str, list[int]]:
        self.tokenizer_calls.append(kwargs)
        assert left == ["query", "query"]
        assert right == ["short", "long"]
        return {"length": [4, 600]}

    def predict(self, pairs: list[tuple[str, str]], **kwargs: object) -> list[float]:
        self.predict_calls.append(kwargs)
        assert pairs == [("query", "short"), ("query", "long")]
        return [2.5, -1.0]


def test_adapter_pins_offline_cpu_loader_and_enforces_pair_truncation() -> None:
    model = FakeModel()
    loads: list[dict[str, object]] = []

    def loader(name: str, **kwargs: object) -> Any:
        assert name == "test/model"
        loads.append(kwargs)
        return model

    adapter = LocalCrossEncoderScorer(
        model_name="test/model",
        model_revision="sha",
        max_sequence_length=128,
        model_loader=loader,
    )
    assert adapter.score(()) == ()
    assert adapter.score((("query", "short"), ("query", "long"))) == (
        PairScore(2.5, 4),
        PairScore(-1.0, 600),
    )
    assert loads == [
        {
            "revision": "sha",
            "device": "cpu",
            "local_files_only": True,
            "trust_remote_code": False,
            "max_length": 128,
            "model_kwargs": {"use_safetensors": False},
        }
    ]
    assert model.tokenizer_calls[0]["truncation"] is False
    assert model.tokenizer_calls[0]["add_special_tokens"] is True
    assert model.predict_calls[0]["processing_kwargs"] == {
        "text": {
            "max_length": 128,
            "truncation": "longest_first",
            "padding": True,
        }
    }


def test_adapter_cache_miss_has_actionable_error() -> None:
    def loader(name: str, **kwargs: object) -> Any:
        raise OSError("missing weights")

    with pytest.raises(RerankerUnavailableError, match="prefetch"):
        LocalCrossEncoderScorer(
            model_name="model",
            model_revision="sha",
            max_sequence_length=512,
            model_loader=loader,
        )


@pytest.mark.parametrize("values", [[], [1.0], [[1.0], [2.0]], [math.inf, 1.0]])
def test_adapter_rejects_wrong_shape_count_and_nonfinite_scores(
    values: list[Any],
) -> None:
    class BadModel(FakeModel):
        def predict(self, pairs: list[tuple[str, str]], **kwargs: object) -> Any:
            return values

    adapter = LocalCrossEncoderScorer(
        model_name="model",
        model_revision="sha",
        max_sequence_length=512,
        model_loader=lambda *_args, **_kwargs: BadModel(),
    )
    with pytest.raises(ValueError):
        adapter.score((("query", "short"), ("query", "long")))


def test_success_logs_include_model_latency_batch_and_truncation_counts() -> None:
    logger, stream = _logger()
    CrossEncoderReranker(
        _settings(reranker_batch_size=2),
        scorer_factory=FakeScorer,
        logger=logger,
    ).rerank(_query(), _candidates(), limit=1)
    event = json.loads(stream.getvalue())
    assert event["event"] == "rerank_complete"
    assert event["model_name"] == _settings().reranker_model
    assert event["model_revision"] == _settings().reranker_model_revision
    assert event["batch_count"] == 2
    assert event["candidate_count"] == 3
    assert event["truncated_count"] == 1
    assert event["result_count"] == 1
    assert event["duration_ms"] >= 0


def test_reranker_environment_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RERANKER_MODEL_REVISION", "test-revision")
    monkeypatch.setenv("RERANKER_MAX_SEQUENCE_LENGTH", "128")
    monkeypatch.setenv("RERANKER_FALLBACK_ON_UNAVAILABLE", "false")
    settings = _settings()
    assert settings.reranker_model_revision == "test-revision"
    assert settings.reranker_max_sequence_length == 128
    assert settings.reranker_fallback_on_unavailable is False


@pytest.mark.parametrize(
    "kwargs",
    [
        {"reranker_model_revision": ""},
        {"reranker_max_sequence_length": 0},
        {"reranker_max_sequence_length": 513},
        {"reranker_fallback_on_unavailable": "invalid"},
    ],
)
def test_invalid_reranker_settings_rejected(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        _settings(**kwargs)


def test_rerank_diagnostics_enforce_status_and_score_agreement() -> None:
    fields: dict[str, Any] = dict(
        model_name="model",
        model_revision="sha",
        max_sequence_length=512,
        duration_ms=1.0,
    )
    with pytest.raises(ValueError, match="input_tokens"):
        RerankDiagnostics(**fields, status="scored")
    with pytest.raises(ValueError, match="fallback requires"):
        RerankDiagnostics(**fields, status="fallback")
    with pytest.raises(ValueError, match="rerank status"):
        replace(
            _candidates()[0],
            rerank_diagnostics=RerankDiagnostics(
                **fields, status="scored", input_tokens=10
            ),
        )
