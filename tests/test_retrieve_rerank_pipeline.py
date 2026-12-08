from __future__ import annotations

import io
import json
import logging
import os
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts import Chunk, QueryFilters
from doc_grounded_rag.embed import HashEmbeddingProvider
from doc_grounded_rag.index import SQLiteVectorStore, VectorStoreError
from doc_grounded_rag.logging import JsonFormatter, StageError
from doc_grounded_rag.pipeline.embed_index_pipeline import build_embed_index_pipeline
from doc_grounded_rag.pipeline.retrieval_service import RetrievalService
from doc_grounded_rag.pipeline.retrieve_rerank_pipeline import main
from doc_grounded_rag.rerank import CrossEncoderReranker, NoOpReranker
from doc_grounded_rag.rerank.cross_encoder import PairScore, RerankerUnavailableError
from doc_grounded_rag.retrieve import RRFFusion
from doc_grounded_rag.storage import ChunkRecord


@pytest.fixture
def indexed(tmp_path: Path) -> tuple[Settings, tuple[Chunk, ...]]:
    chunks = tuple(
        Chunk(
            chunk_id=str(index),
            doc_id=f"doc-{index}",
            source_file=f"policy {index}.pdf",
            page=index,
            chunk_index=0,
            char_start=0,
            char_end=len(text),
            text=text,
        )
        for index, text in enumerate(
            ("Employees receive medical benefits.", "Submit claims within thirty days.")
        )
    )
    path = tmp_path / "source chunks.jsonl"
    path.write_text(
        "".join(ChunkRecord.from_chunk(c).to_json_line() for c in chunks),
        encoding="utf-8",
    )
    settings = Settings(  # type: ignore[call-arg]
        docs_dir=tmp_path,
        vector_index_path=tmp_path / "index with spaces.sqlite",
        vector_collection_name="retrieval",
        _env_file=None,
    )
    build_embed_index_pipeline(
        index_path=settings.vector_index_path,
        collection_name="retrieval",
        provider=HashEmbeddingProvider(dim=8),
        logger=logging.Logger("build-test"),
    ).run(path)
    return settings, chunks


class FakeScorer:
    def score(self, pairs: Sequence[tuple[str, str]]) -> tuple[PairScore, ...]:
        assert all(query == "medical benefits?" for query, _ in pairs)
        return tuple(
            PairScore(9.0 if "medical" in text else -2.0, 10) for _, text in pairs
        )


def _provider() -> HashEmbeddingProvider:
    return HashEmbeddingProvider(dim=8)


def _logger() -> tuple[logging.Logger, io.StringIO]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    logger = logging.Logger("query-test", level=logging.INFO)
    logger.addHandler(handler)
    return logger, stream


def test_service_runs_all_stages_and_preserves_evidence(
    indexed: tuple[Settings, tuple[Chunk, ...]],
) -> None:
    settings, chunks = indexed
    logger, stream = _logger()
    before = settings.vector_index_path.read_bytes()
    service = RetrievalService(
        settings,
        provider_factory=_provider,
        logger=logger,
        reranker=CrossEncoderReranker(
            settings, scorer_factory=FakeScorer, logger=logger
        ),
    )
    result = service.run(query_id="q-1", text="  MEDICAL benefits? ")
    payload = json.loads(result.to_json())
    assert payload["schema_version"] == "retrieval_result.v1"
    assert payload["succeeded"] is True and payload["status"] == "ok"
    assert result.query.original_text == "  MEDICAL benefits? "
    assert result.query.normalized_text == "medical benefits?"
    assert result.candidates[0].chunk == chunks[0]
    assert result.candidates[0].scores.keyword_score is not None
    assert result.candidates[0].scores.dense_score is not None
    assert result.candidates[0].scores.fusion_score is not None
    assert result.candidates[0].scores.rerank_score == 9.0
    assert payload["index"]["embedding_model"] == _provider().model_name
    assert settings.vector_index_path.read_bytes() == before
    finishes = [
        entry
        for line in stream.getvalue().splitlines()
        if (entry := json.loads(line))["event"] == "stage_finish"
    ]
    assert [entry["stage"] for entry in finishes] == [
        "normalization",
        "index",
        "dense",
        "keyword",
        "fusion",
        "reranking",
    ]
    assert [entry["candidate_count"] for entry in finishes] == [1, 2, 2, 1, 2, 2]
    assert all(
        entry["duration_ms"] >= 0 and entry["query_id"] == "q-1" for entry in finishes
    )


def test_filters_and_candidate_budgets_are_enforced(
    indexed: tuple[Settings, tuple[Chunk, ...]],
) -> None:
    settings, chunks = indexed
    settings.dense_top_k = 1
    settings.keyword_top_k = 1
    settings.rerank_candidate_count = 1
    settings.final_result_count = 1
    result = RetrievalService(
        settings, provider_factory=_provider, reranker=NoOpReranker()
    ).run(
        query_id="filter",
        text="medical benefits?",
        filters=QueryFilters(
            doc_ids=frozenset({"doc-1"}),
            source_files=frozenset({"policy 1.pdf"}),
            pages=frozenset({1}),
        ),
    )
    assert tuple(c.chunk for c in result.candidates) == (chunks[1],)
    assert result.candidates[0].scores.keyword_score is None


@pytest.mark.parametrize("empty_collection", [False, True])
def test_empty_results_succeed_without_loading_models(
    indexed: tuple[Settings, tuple[Chunk, ...]],
    empty_collection: bool,
) -> None:
    settings, _ = indexed
    if empty_collection:
        SQLiteVectorStore(settings.vector_index_path, "retrieval").delete(("0", "1"))

    def fail_load() -> HashEmbeddingProvider:
        pytest.fail("empty retrieval must not load models")

    result = RetrievalService(settings, provider_factory=fail_load).run(
        query_id="empty",
        text="medical benefits?",
        filters=QueryFilters()
        if empty_collection
        else QueryFilters(pages=frozenset({99})),
    )
    assert result.candidates == ()
    assert result.to_dict()["status"] == "empty"
    assert result.to_dict()["succeeded"] is True


def test_snapshot_keeps_both_channels_consistent_during_index_changes(
    indexed: tuple[Settings, tuple[Chunk, ...]],
) -> None:
    settings, chunks = indexed
    store = SQLiteVectorStore(settings.vector_index_path, "retrieval")

    def mutate_after_snapshot() -> HashEmbeddingProvider:
        store.delete(("0", "1"))
        return _provider()

    service = RetrievalService(
        settings, provider_factory=mutate_after_snapshot, reranker=NoOpReranker()
    )
    result = service.run(query_id="snapshot", text="medical benefits?")
    assert {c.chunk for c in result.candidates} == set(chunks)
    assert any(c.scores.keyword_score is not None for c in result.candidates)
    assert store.list_rows() == ()
    assert service.run(query_id="fresh", text="medical benefits?").candidates == ()


def test_missing_index_is_not_created(tmp_path: Path) -> None:
    missing = tmp_path / "missing.sqlite"
    with pytest.raises(StageError) as error:
        RetrievalService(Settings(docs_dir=tmp_path, vector_index_path=missing)).run(
            query_id="missing", text="policy"
        )
    assert error.value.stage == "index"
    assert not missing.exists()


def test_unbootstrapped_and_corrupt_indexes_report_index_stage(
    indexed: tuple[Settings, tuple[Chunk, ...]],
) -> None:
    settings, _ = indexed
    settings.vector_collection_name = "absent"
    with pytest.raises(StageError, match="not bootstrapped") as error:
        RetrievalService(settings, provider_factory=_provider).run(
            query_id="missing", text="policy"
        )
    assert error.value.stage == "index"
    settings.vector_index_path.write_bytes(b"not a database")
    with pytest.raises(StageError) as corrupt:
        RetrievalService(settings, provider_factory=_provider).run(
            query_id="bad", text="policy"
        )
    assert corrupt.value.stage == "index"


def test_default_model_mismatch_fails_before_loading(
    indexed: tuple[Settings, tuple[Chunk, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    import doc_grounded_rag.pipeline.retrieval_service as module

    settings, _ = indexed

    def fail_load(**kwargs: Any) -> HashEmbeddingProvider:
        pytest.fail("mismatch must fail before loading model")

    monkeypatch.setattr(module, "SentenceTransformerEmbeddingProvider", fail_load)
    with pytest.raises(StageError, match="mismatch") as error:
        RetrievalService(settings).run(query_id="mismatch", text="policy")
    assert error.value.stage == "dense"


def test_injected_model_dimension_mismatch_fails(
    indexed: tuple[Settings, tuple[Chunk, ...]],
) -> None:
    settings, _ = indexed
    with pytest.raises(StageError, match="mismatch"):
        RetrievalService(
            settings, provider_factory=lambda: HashEmbeddingProvider(dim=16)
        ).run(query_id="mismatch", text="policy")


def test_empty_query_fails_before_index_access(tmp_path: Path) -> None:
    with pytest.raises(StageError) as error:
        RetrievalService(Settings(docs_dir=tmp_path)).run(query_id="blank", text="   ")
    assert error.value.stage == "normalization"


@pytest.mark.parametrize("component", ["dense", "keyword", "fusion", "reranking"])
def test_stage_failures_are_identified(
    indexed: tuple[Settings, tuple[Chunk, ...]],
    monkeypatch: pytest.MonkeyPatch,
    component: str,
) -> None:
    import doc_grounded_rag.pipeline.retrieval_service as module

    settings, _ = indexed

    def fail(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("injected failure")

    if component == "keyword":
        monkeypatch.setattr(module, "BM25KeywordRetriever", fail)
    elif component == "fusion":
        monkeypatch.setattr(RRFFusion, "fuse", fail)
    elif component == "reranking":
        monkeypatch.setattr(NoOpReranker, "rerank", fail)
    with pytest.raises(StageError) as error:
        RetrievalService(
            settings,
            provider_factory=fail if component == "dense" else _provider,
            reranker=NoOpReranker(),
        ).run(query_id="failed", text="policy")
    assert error.value.stage == component
    assert isinstance(error.value.__cause__, RuntimeError)


def test_cli_emits_one_json_object_and_stderr_logs(
    indexed: tuple[Settings, tuple[Chunk, ...]],
) -> None:
    settings, _ = indexed
    out, err = io.StringIO(), io.StringIO()
    code = main(
        [
            "--query",
            "  MEDICAL benefits? ",
            "--query-id",
            "cli",
            "--index",
            str(settings.vector_index_path),
            "--collection",
            "retrieval",
            "--doc-id",
            "doc-0",
            "--page",
            "0",
            "--source-file",
            "policy 0.pdf",
            "--limit",
            "1",
        ],
        stdout=out,
        stderr=err,
        provider_factory=_provider,
        reranker=CrossEncoderReranker(
            settings, scorer_factory=FakeScorer, logger=logging.Logger("fake")
        ),
    )
    assert code == 0
    assert len(out.getvalue().splitlines()) == 1
    payload = json.loads(out.getvalue())
    assert payload["query"]["query_id"] == "cli"
    assert len(payload["candidates"]) == 1
    assert payload["candidates"][0]["chunk"]["doc_id"] == "doc-0"
    assert all(
        json.loads(line)["query_id"] == "cli" for line in err.getvalue().splitlines()
    )


def test_cli_fallback_is_success_with_explicit_status(
    indexed: tuple[Settings, tuple[Chunk, ...]],
) -> None:
    settings, _ = indexed

    def unavailable() -> Any:
        raise RerankerUnavailableError("test cache miss")

    out = io.StringIO()
    code = main(
        [
            "--query",
            "medical benefits?",
            "--index",
            str(settings.vector_index_path),
            "--collection",
            "retrieval",
        ],
        stdout=out,
        stderr=io.StringIO(),
        provider_factory=_provider,
        reranker=CrossEncoderReranker(
            settings, scorer_factory=unavailable, logger=logging.Logger("fake")
        ),
    )
    assert code == 0
    assert json.loads(out.getvalue())["status"] == "fallback"


@pytest.mark.parametrize(
    ("extra", "stage"),
    [
        (["--limit", "0"], "configuration"),
        (["--page", "-1"], "normalization"),
        ([], "index"),
    ],
)
def test_cli_failures_have_structured_errors(
    tmp_path: Path, extra: list[str], stage: str
) -> None:
    out = io.StringIO()
    code = main(
        ["--query", "policy", "--index", str(tmp_path / "missing.sqlite"), *extra],
        stdout=out,
        stderr=io.StringIO(),
    )
    assert code == 1
    payload = json.loads(out.getvalue())
    assert payload["succeeded"] is False
    assert payload["error"]["stage"] == stage


def test_module_help_and_error_exit_work_as_subprocess(tmp_path: Path) -> None:
    help_result = subprocess.run(
        [
            sys.executable,
            "-m",
            "doc_grounded_rag.pipeline.retrieve_rerank_pipeline",
            "--help",
        ],
        capture_output=True,
        text=True,
    )
    assert help_result.returncode == 0
    assert "--strict-rerank" in help_result.stdout
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "doc_grounded_rag.pipeline.retrieve_rerank_pipeline",
            "--query",
            "policy",
            "--index",
            str(tmp_path / "absent.sqlite"),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert json.loads(result.stdout)["error"]["stage"] == "index"
    assert "stage_error" in result.stderr


def test_snapshot_search_validates_vector_and_preserves_stable_ties(
    indexed: tuple[Settings, tuple[Chunk, ...]],
) -> None:
    settings, _ = indexed
    snapshot = SQLiteVectorStore(
        settings.vector_index_path, "retrieval"
    ).read_snapshot()
    hits = snapshot.query((0.0,) * 8, limit=2)
    assert [hit.row.row_id for hit in hits] == ["0", "1"]
    with pytest.raises(VectorStoreError):
        snapshot.query((float("nan"),) * 8, limit=1)
    with pytest.raises(VectorStoreError):
        snapshot.query((1.0,), limit=1)
    with pytest.raises(ValueError):
        snapshot.query((0.0,) * 8, limit=0)


def test_cli_empty_success_and_help_ignore_model_availability(
    indexed: tuple[Settings, tuple[Chunk, ...]],
    tmp_path: Path,
) -> None:
    settings, _ = indexed
    schema = (
        SQLiteVectorStore(settings.vector_index_path, "retrieval")
        .read_snapshot()
        .schema
    )
    empty_path = tmp_path / "empty model index.sqlite"
    SQLiteVectorStore(empty_path, "retrieval").bootstrap_collection(
        replace(
            schema,
            model_name=settings.embedding_model,
            model_version=settings.embedding_model_revision,
            dim=384,
        )
    )
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "doc_grounded_rag.pipeline.retrieve_rerank_pipeline",
            "--query",
            "policy",
            "--index",
            str(empty_path),
            "--collection",
            "retrieval",
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    payload = json.loads(result.stdout)
    assert payload["status"] == "empty" and payload["candidates"] == []
    assert payload["succeeded"] is True
    help_result = subprocess.run(
        [
            sys.executable,
            "-m",
            "doc_grounded_rag.pipeline.retrieve_rerank_pipeline",
            "--help",
        ],
        env={**os.environ, "FINAL_RESULT_COUNT": "invalid"},
        capture_output=True,
        text=True,
    )
    assert help_result.returncode == 0


def test_cli_strict_flag_disables_unavailable_fallback(
    indexed: tuple[Settings, tuple[Chunk, ...]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import doc_grounded_rag.pipeline.retrieval_service as module

    settings, _ = indexed

    def unavailable() -> Any:
        raise RerankerUnavailableError("test missing cache")

    def reranker_factory(config: Settings, **kwargs: Any) -> CrossEncoderReranker:
        return CrossEncoderReranker(config, scorer_factory=unavailable, **kwargs)

    monkeypatch.setattr(module, "CrossEncoderReranker", reranker_factory)
    out, err = io.StringIO(), io.StringIO()
    code = main(
        [
            "--query",
            "policy",
            "--index",
            str(settings.vector_index_path),
            "--collection",
            "retrieval",
            "--strict-rerank",
        ],
        stdout=out,
        stderr=err,
        provider_factory=_provider,
    )
    assert code == 1
    assert json.loads(out.getvalue())["error"]["stage"] == "reranking"
    assert "rerank_fallback" not in err.getvalue()
