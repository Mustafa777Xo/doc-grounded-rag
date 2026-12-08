from __future__ import annotations

import io
import json
import logging
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

import pytest

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts import (
    RetrievalCandidate,
    RetrievalQuery,
    RetrievalResult,
)
from doc_grounded_rag.contracts.retrieval import (
    RetrievalMode,
    RetrieverSource,
    ScoreProvenance,
)
from doc_grounded_rag.embed import HashEmbeddingProvider
from doc_grounded_rag.eval.dataset import (
    EvaluationDataset,
    EvaluationQuery,
    canonical_sha256,
    load_dataset,
)
from doc_grounded_rag.eval.retrieval_runner import (
    aggregate,
    compare_to_dense,
    evaluate_queries,
)
from doc_grounded_rag.index import SQLiteVectorStore
from doc_grounded_rag.logging import StageError
from doc_grounded_rag.pipeline.embed_index_pipeline import build_embed_index_pipeline
from doc_grounded_rag.pipeline.evaluate_retrieval import main, run_comparison
from doc_grounded_rag.rerank import CrossEncoderReranker
from doc_grounded_rag.rerank.cross_encoder import PairScore, RerankerUnavailableError

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/evaluation/benefits_v1"
PIN = ROOT / "configs/evaluation/benefits-v1.pin.json"
LOGGER = logging.Logger("evaluation-test")


@pytest.fixture
def indexed(tmp_path: Path) -> tuple[EvaluationDataset, Settings]:
    dataset = load_dataset(FIXTURE / "manifest.json")
    settings = Settings(  # type: ignore[call-arg]
        docs_dir=tmp_path,
        vector_index_path=tmp_path / "evaluation index.sqlite",
        vector_collection_name="benefits",
        final_result_count=5,
        dense_top_k=8,
        keyword_top_k=8,
        rerank_candidate_count=10,
        _env_file=None,
    )
    build_embed_index_pipeline(
        index_path=settings.vector_index_path,
        collection_name="benefits",
        provider=HashEmbeddingProvider(dim=8),
        logger=LOGGER,
    ).run(FIXTURE / "chunks.jsonl")
    return dataset, settings


class FakeScorer:
    def score(self, pairs: Sequence[tuple[str, str]]) -> tuple[PairScore, ...]:
        # Deliberately lexical test double; not a model quality measurement.
        return tuple(
            PairScore(float(len(set(q.split()) & set(t.split()))), 20) for q, t in pairs
        )


def _reranker(settings: Settings) -> CrossEncoderReranker:
    return CrossEncoderReranker(settings, scorer_factory=FakeScorer, logger=LOGGER)


def _unavailable_scorer() -> FakeScorer:
    raise RerankerUnavailableError("test weights unavailable")


def _report(
    dataset: EvaluationDataset, settings: Settings, **kwargs: Any
) -> dict[str, Any]:
    return cast(
        dict[str, Any],
        json.loads(
            json.dumps(run_comparison(dataset, settings, logger=LOGGER, **kwargs))
        ),
    )


def test_four_modes_share_corpus_and_record_versions_budgets_and_deltas(
    indexed: tuple[EvaluationDataset, Settings],
) -> None:
    dataset, settings = indexed
    calls = 0

    def provider() -> HashEmbeddingProvider:
        nonlocal calls
        calls += 1
        return HashEmbeddingProvider(dim=8)

    before = settings.vector_index_path.read_bytes()
    report = _report(
        dataset, settings, provider_factory=provider, reranker_factory=_reranker
    )
    assert report["succeeded"] is True
    assert calls == 3  # One model instance per dense-capable mode, not per query.
    assert len(report["per_query"]) == 16 * 4
    assert set(report["aggregates"]) == {m.value for m in RetrievalMode}
    assert report["baseline_mode"] == "dense"
    assert len(report["deltas_vs_dense"]) == 3
    assert report["configuration"]["reranker_fallback_on_unavailable"] is False
    assert settings.reranker_fallback_on_unavailable is True
    assert report["configuration"]["final_result_count"] == 5
    assert report["configuration"]["rerank_candidate_count"] == 10
    assert report["dataset"]["queries_sha256"] == dataset.manifest.queries_sha256
    assert report["configuration"]["dataset_pin"] == json.loads(PIN.read_text())
    assert report["configuration"]["selected_queries_sha256"] == canonical_sha256(
        [q.model_dump(mode="json") for q in dataset.queries if q.split == "dev"]
    )
    assert len(report["index"]["sha256"]) == 64
    assert report["index"]["schema"]["model_name"] == HashEmbeddingProvider().model_name
    assert report["environment"]["packages"]["bm25s"] == "0.3.10"
    assert len(report["environment"]["rag_source_sha256"]) == 64
    assert all(report["injected_components"].values())
    for row in report["per_query"]:
        assert row["query"]["split"] == "dev"
        assert len(row["result"]["candidates"]) <= 5
        assert (
            row["metrics"] is None
            if not row["query"]["answerable"]
            else row["metrics"] is not None
        )
        for candidate in row["result"]["candidates"]:
            scores = candidate["scores"]
            if row["mode"] == "dense":
                assert scores["dense_score"] is not None
                assert (
                    scores["keyword_score"]
                    is scores["fusion_score"]
                    is scores["rerank_score"]
                    is None
                )
            if row["mode"] == "keyword":
                assert scores["keyword_score"] is not None
                assert (
                    scores["dense_score"]
                    is scores["fusion_score"]
                    is scores["rerank_score"]
                    is None
                )
            if row["mode"] == "hybrid":
                assert (
                    scores["fusion_score"] is not None
                    and scores["rerank_score"] is None
                )
            if row["mode"] == "hybrid_rerank":
                assert scores["rerank_score"] is not None
    assert settings.vector_index_path.read_bytes() == before


def test_repeated_runs_keep_order_metrics_and_fingerprints(
    indexed: tuple[EvaluationDataset, Settings],
) -> None:
    dataset, settings = indexed
    first, second = [
        _report(
            dataset,
            settings,
            split="test",
            provider_factory=lambda: HashEmbeddingProvider(dim=8),
            reranker_factory=_reranker,
        )
        for _ in range(2)
    ]
    for field in ("configuration_sha256", "index", "deltas_vs_dense"):
        assert first[field] == second[field]
    assert len(first["per_query"]) == 12 * 4
    for left, right in zip(first["per_query"], second["per_query"], strict=True):
        assert left["metrics"] == right["metrics"]
        assert [c["chunk"]["chunk_id"] for c in left["result"]["candidates"]] == [
            c["chunk"]["chunk_id"] for c in right["result"]["candidates"]
        ]


def test_keyword_does_not_load_models_and_can_return_zero_results(
    indexed: tuple[EvaluationDataset, Settings],
) -> None:
    dataset, settings = indexed
    query = dataset.queries[15].model_copy(update={"query": "zzzxxyy"})
    dataset = replace(dataset, queries=(query,))
    with pytest.raises(ValueError, match="query fingerprint mismatch"):
        run_comparison(dataset, settings)
    dataset = replace(
        dataset,
        manifest=dataset.manifest.model_copy(
            update={
                "dataset_id": "empty-keyword-fixture.v1",
                "split_counts": {"dev": 1, "test": 0},
                "queries_sha256": canonical_sha256([query.model_dump(mode="json")]),
            }
        ),
    )

    def fail() -> HashEmbeddingProvider:
        pytest.fail("keyword-only must not construct a model")

    report = _report(
        dataset, settings, modes=(RetrievalMode.KEYWORD,), provider_factory=fail
    )
    assert report["succeeded"]
    assert report["per_query"][0]["status"] == "empty"
    summary = report["aggregates"]["keyword"]
    assert summary["zero_results"] == summary["no_answer_zero_results"] == 1
    assert summary["metrics"]["mrr"] is None
    assert report["baseline_mode"] is None


def test_reranker_failure_is_recorded_for_every_query_other_modes_survive(
    indexed: tuple[EvaluationDataset, Settings],
) -> None:
    dataset, settings = indexed
    report = _report(
        dataset,
        settings,
        provider_factory=lambda: HashEmbeddingProvider(dim=8),
        reranker_factory=lambda s: CrossEncoderReranker(
            s, scorer_factory=_unavailable_scorer, logger=LOGGER
        ),
    )
    assert report["succeeded"] is False
    assert report["aggregates"]["hybrid_rerank"]["failed"] == 16
    assert report["aggregates"]["hybrid_rerank"]["no_answer_failures"] == 2
    assert report["aggregates"]["hybrid_rerank"]["zero_results"] == 0
    assert report["aggregates"]["hybrid_rerank"]["metrics"]["mrr"] == 0
    assert all(
        report["aggregates"][m]["failed"] == 0 for m in ("dense", "keyword", "hybrid")
    )
    assert all(
        row["error"]["stage"] == "reranking"
        for row in report["per_query"]
        if row["mode"] == "hybrid_rerank"
    )


def test_wrong_model_fails_dense_modes_before_model_loading(
    indexed: tuple[EvaluationDataset, Settings],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dataset, settings = indexed

    def fail(**kwargs: object) -> None:
        pytest.fail("incompatible index must be rejected before model loading")

    monkeypatch.setattr(
        "doc_grounded_rag.pipeline.evaluate_retrieval.SentenceTransformerEmbeddingProvider",
        fail,
    )
    report = _report(dataset, settings)
    assert report["aggregates"]["keyword"]["succeeded"] == 16
    assert report["aggregates"]["dense"]["failed"] == 16


def test_index_corpus_mismatch_is_preflight_error(
    indexed: tuple[EvaluationDataset, Settings],
) -> None:
    dataset, settings = indexed
    store = SQLiteVectorStore(settings.vector_index_path, collection_name="benefits")
    store.delete([dataset.chunks[0].chunk_id])
    with pytest.raises(ValueError, match="index corpus"):
        run_comparison(dataset, settings)


@pytest.mark.parametrize(
    "options",
    [
        {"split": "all"},
        {"k": 0},
        {"k": 6},
        {"modes": ()},
        {"modes": (RetrievalMode.DENSE, RetrievalMode.DENSE)},
    ],
)
def test_bad_run_configuration_rejected(
    indexed: tuple[EvaluationDataset, Settings], options: dict[str, Any]
) -> None:
    with pytest.raises(ValueError):
        run_comparison(*indexed, **options)


def test_snapshot_is_reused_even_if_index_changes_during_run(
    indexed: tuple[EvaluationDataset, Settings],
) -> None:
    dataset, settings = indexed
    store = SQLiteVectorStore(settings.vector_index_path, collection_name="benefits")

    def provider() -> HashEmbeddingProvider:
        store.delete([c.chunk_id for c in dataset.chunks])
        return HashEmbeddingProvider(dim=8)

    report = _report(
        dataset, settings, provider_factory=provider, reranker_factory=_reranker
    )
    assert report["succeeded"]
    assert all(
        row["result"]["candidates"]
        for row in report["per_query"]
        if row["mode"] == "dense"
    )
    assert store.list_rows() == ()


def _result(
    query: EvaluationQuery, dataset: EvaluationDataset, ids: Sequence[str]
) -> RetrievalResult:
    chunks = {c.chunk_id: c for c in dataset.chunks}
    return RetrievalResult(
        query=RetrievalQuery(query.query_id, query.query, query.query),
        candidates=tuple(
            RetrievalCandidate(
                chunk=chunks[key],
                scores=ScoreProvenance(dense_score=1.0),
                sources=frozenset({RetrieverSource.DENSE}),
            )
            for key in ids
        ),
        index_path="fixture.sqlite",
        collection_name="benefits",
        embedding_model="test",
        embedding_model_revision="1",
        embedding_dim=8,
    )


def test_failures_and_empty_queries_are_distinct_and_do_not_inflate_means() -> None:
    dataset = load_dataset(FIXTURE / "manifest.json")
    queries = (
        dataset.queries[0],
        dataset.queries[1],
        dataset.queries[2],
        dataset.queries[15],
        dataset.queries[26],
    )

    def run(query: EvaluationQuery, mode: RetrievalMode) -> RetrievalResult:
        if query in (queries[1], queries[4]):
            raise StageError(
                stage="dense", correlation_id=query.query_id, message="test failure"
            )
        return _result(
            query, dataset, query.relevant_chunk_ids if query == queries[0] else ()
        )

    ticks = iter(range(10))
    records = evaluate_queries(
        queries, run, mode=RetrievalMode.DENSE, k=1, clock=lambda: float(next(ticks))
    )
    summary = aggregate(records)
    assert summary["failed"] == 2 and summary["zero_results"] == 2
    assert summary["no_answer_zero_results"] == summary["answerable_zero_results"] == 1
    assert summary["no_answer_failures"] == 1
    assert summary["metrics"] == {
        "precision_at_k": 1 / 3,
        "recall_at_k": 1 / 3,
        "mrr": 1 / 3,
        "ndcg_at_k": 1 / 3,
    }
    assert summary["latency_ms"] == {"p50": 1000, "p95": 1000, "p99": 1000}
    hybrid = evaluate_queries(
        queries,
        lambda q, m: _result(q, dataset, q.relevant_chunk_ids),
        mode=RetrievalMode.HYBRID,
        k=1,
    )
    comparison = json.loads(json.dumps(compare_to_dense((*records, *hybrid))))
    assert comparison["hybrid"]["mean_delta"]["mrr"] == pytest.approx(2 / 3)


def test_duplicate_hits_and_wrong_query_are_query_failures() -> None:
    dataset = load_dataset(FIXTURE / "manifest.json")
    query = dataset.queries[0]
    result = _result(query, dataset, query.relevant_chunk_ids * 2)
    records = evaluate_queries(
        (query,), lambda q, m: result, mode=RetrievalMode.DENSE, k=1
    )
    assert records[0].error is not None and "unique" in records[0].error["message"]
    wrong = _result(dataset.queries[1], dataset, ())
    records = evaluate_queries(
        (query,), lambda q, m: wrong, mode=RetrievalMode.DENSE, k=1
    )
    assert records[0].error is not None and "query ID" in records[0].error["message"]


def test_cli_persists_partial_failure_and_never_overwrites(
    indexed: tuple[EvaluationDataset, Settings], tmp_path: Path
) -> None:
    _, settings = indexed
    report_path = tmp_path / "reports" / "dev.json"
    args = [
        "--manifest",
        str(FIXTURE / "manifest.json"),
        "--index",
        str(settings.vector_index_path),
        "--collection",
        "benefits",
        "--output",
        str(report_path),
    ]
    output, errors = io.StringIO(), io.StringIO()
    code = main(args, stdout=output, stderr=errors)
    assert code == 1  # Hash index cannot be queried by the production dense model.
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert len(report["per_query"]) == 64
    assert report["aggregates"]["keyword"]["failed"] == 0
    assert report["aggregates"]["dense"]["failed"] == 16
    assert json.loads(output.getvalue())["succeeded"] is False
    assert "stage_start" in errors.getvalue()
    before = report_path.read_bytes()
    assert main(args, stdout=io.StringIO()) == 1
    assert report_path.read_bytes() == before


def test_keyword_cli_subprocess_runs_without_models(
    indexed: tuple[EvaluationDataset, Settings], tmp_path: Path
) -> None:
    _, settings = indexed
    output = tmp_path / "keyword report.json"
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "doc_grounded_rag.pipeline.evaluate_retrieval",
            "--manifest",
            str(FIXTURE / "manifest.json"),
            "--dataset-pin",
            str(PIN),
            "--index",
            str(settings.vector_index_path),
            "--collection",
            "benefits",
            "--mode",
            "keyword",
            "--split",
            "test",
            "--output",
            str(output),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert json.loads(completed.stdout)["succeeded"]
    report = json.loads(output.read_text(encoding="utf-8"))
    assert len(report["per_query"]) == 12
    assert report["configuration"]["split"] == "test"


@pytest.mark.parametrize("changed", ["manifest_sha256", "dataset_id", "missing_id"])
def test_invalid_pin_fails_before_opening_index(tmp_path: Path, changed: str) -> None:
    pin = json.loads(PIN.read_text())
    if changed == "missing_id":
        del pin["dataset_id"]
    else:
        pin[changed] = "0" * 64
    supplied = tmp_path / "pin.json"
    supplied.write_text(json.dumps(pin), encoding="utf-8")
    index = tmp_path / "unused.sqlite"
    report = tmp_path / "report.json"
    output = io.StringIO()
    assert (
        main(
            [
                "--manifest",
                str(FIXTURE / "manifest.json"),
                "--dataset-pin",
                str(supplied),
                "--index",
                str(index),
                "--output",
                str(report),
            ],
            stdout=output,
        )
        == 1
    )
    assert json.loads(output.getvalue())["error"]["stage"] == "dataset"
    assert not index.exists() and not report.exists()


def test_missing_dataset_is_preflight_failure_without_report(tmp_path: Path) -> None:
    output = io.StringIO()
    path = tmp_path / "report.json"
    assert (
        main(
            [
                "--manifest",
                str(tmp_path / "missing.json"),
                "--index",
                str(tmp_path / "index.sqlite"),
                "--output",
                str(path),
            ],
            stdout=output,
        )
        == 1
    )
    assert not path.exists()
    assert json.loads(output.getvalue())["error"]["stage"] == "dataset"


def test_fallback_is_not_scored_as_reranked_success(
    indexed: tuple[EvaluationDataset, Settings],
) -> None:
    dataset, settings = indexed

    def fallback(s: Settings) -> CrossEncoderReranker:
        # Even an injected reranker that ignores strict mode cannot inflate scores.
        return CrossEncoderReranker(
            s.model_copy(update={"reranker_fallback_on_unavailable": True}),
            scorer_factory=_unavailable_scorer,
            logger=LOGGER,
        )

    report = _report(
        dataset,
        settings,
        modes=(RetrievalMode.HYBRID_RERANK,),
        provider_factory=lambda: HashEmbeddingProvider(dim=8),
        reranker_factory=fallback,
    )
    assert not report["succeeded"]
    assert report["aggregates"]["hybrid_rerank"]["failed"] == 16
    row = report["per_query"][0]
    assert row["result"]["status"] == "fallback" and row["metrics"] is None


def test_cli_all_modes_with_explicit_test_doubles(
    indexed: tuple[EvaluationDataset, Settings], tmp_path: Path
) -> None:
    _, settings = indexed
    path = tmp_path / "all modes.json"
    stdout = io.StringIO()
    code = main(
        [
            "--manifest",
            str(FIXTURE / "manifest.json"),
            "--index",
            str(settings.vector_index_path),
            "--collection",
            "benefits",
            "--output",
            str(path),
            "--k",
            "3",
            "--limit",
            "3",
            "--dense-top-k",
            "6",
            "--keyword-top-k",
            "6",
            "--rerank-candidates",
            "8",
            "--rrf-k",
            "40",
        ],
        stdout=stdout,
        stderr=io.StringIO(),
        provider_factory=lambda: HashEmbeddingProvider(dim=8),
        reranker_factory=_reranker,
    )
    assert code == 0 and json.loads(stdout.getvalue())["succeeded"]
    report = json.loads(path.read_text(encoding="utf-8"))
    assert (
        report["configuration"]["k"]
        == report["configuration"]["final_result_count"]
        == 3
    )
    assert report["configuration"]["fusion_rrf_k"] == 40
    assert report["configuration"]["rerank_candidate_count"] == 8
