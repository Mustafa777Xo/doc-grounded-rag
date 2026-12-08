"""Run reproducible retrieval comparisons against a validated, fixed corpus."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import platform
import sys
import time
from collections.abc import Callable, Sequence
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import TextIO

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts import Chunk, RetrievalResult
from doc_grounded_rag.contracts.retrieval import RetrievalMode
from doc_grounded_rag.embed import (
    EmbeddingProvider,
    SentenceTransformerEmbeddingProvider,
)
from doc_grounded_rag.embed.sentence_transformer import DEFAULT_EMBEDDING_DIMENSION
from doc_grounded_rag.eval.dataset import (
    DatasetPin,
    EvaluationDataset,
    EvaluationQuery,
    canonical_sha256,
    load_dataset,
    read_json,
)
from doc_grounded_rag.eval.retrieval_metrics import METRICS_VERSION
from doc_grounded_rag.eval.retrieval_runner import (
    QueryEvaluation,
    aggregate,
    compare_to_dense,
    evaluate_queries,
)
from doc_grounded_rag.index import SQLiteVectorStore
from doc_grounded_rag.index.vector_store import (
    VectorIndexSnapshot,
    VectorStoreSchemaError,
)
from doc_grounded_rag.logging import JsonFormatter
from doc_grounded_rag.pipeline.retrieval_service import RetrievalService, _chunks
from doc_grounded_rag.rerank import Reranker

REPORT_VERSION = "retrieval_comparison.v1"
RerankerFactory = Callable[[Settings], Reranker]


def _environment() -> dict[str, object]:
    packages = {}
    for name in (
        "doc-grounded-rag",
        "sentence-transformers",
        "transformers",
        "torch",
        "numpy",
        "scipy",
        "bm25s",
        "pydantic",
    ):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = "unavailable"
    package_root = Path(__file__).resolve().parents[1]
    source_hash = hashlib.sha256()
    for path in sorted(package_root.rglob("*.py")):
        source_hash.update(path.relative_to(package_root).as_posix().encode("utf-8"))
        source_hash.update(b"\0")
        source_hash.update(path.read_text(encoding="utf-8").encode("utf-8"))
        source_hash.update(b"\0")
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "packages": packages,
        "rag_source_sha256": source_hash.hexdigest(),
    }


def validate_snapshot_chunks(
    chunks: Sequence[Chunk], snapshot: VectorIndexSnapshot
) -> None:
    expected = {c.chunk_id: c for c in chunks}
    actual = {c.chunk_id: c for c in _chunks(snapshot)}
    if len(actual) != len(snapshot.rows) or actual != expected:
        raise ValueError("index corpus does not exactly match the evaluation dataset")


def run_comparison(
    dataset: EvaluationDataset,
    settings: Settings,
    *,
    split: str = "dev",
    k: int = 5,
    modes: Sequence[RetrievalMode] = tuple(RetrievalMode),
    provider_factory: Callable[[], EmbeddingProvider] | None = None,
    reranker_factory: RerankerFactory | None = None,
    logger: logging.Logger | None = None,
    on_evaluated: Callable[[QueryEvaluation], None] | None = None,
) -> dict[str, object]:
    if split not in {"dev", "test"}:
        raise ValueError("split must be dev or test")
    if type(k) is not int or k < 1 or k > settings.final_result_count:
        raise ValueError("k must be positive and no greater than final_result_count")
    selected_modes = tuple(RetrievalMode(m) for m in modes)
    if not selected_modes or len(set(selected_modes)) != len(selected_modes):
        raise ValueError("modes must be nonempty and unique")
    dataset.verify_contents()
    queries = tuple(q for q in dataset.queries if q.split == split)
    if not queries:
        raise ValueError("selected split has no queries")
    settings = settings.model_copy(
        update={"reranker_fallback_on_unavailable": False}, deep=True
    )
    started = time.perf_counter()
    snapshot = SQLiteVectorStore(
        settings.vector_index_path, collection_name=settings.vector_collection_name
    ).read_snapshot()
    validate_snapshot_chunks(dataset.chunks, snapshot)
    setup_ms = (time.perf_counter() - started) * 1000
    index_hash = canonical_sha256(
        {
            "schema": snapshot.schema.to_dict(),
            "rows": [
                {
                    "embedding": row.embedding.to_dict(),
                    "metadata": row.metadata.to_dict(),
                }
                for row in sorted(snapshot.rows, key=lambda row: row.row_id)
            ],
        }
    )
    records: list[QueryEvaluation] = []
    summaries: dict[str, object] = {}
    for mode in selected_modes:
        # One provider per mode: no cross-mode model-cache timing advantage.
        provider: EmbeddingProvider | None = None

        def get_provider() -> EmbeddingProvider:
            nonlocal provider
            if provider is None:
                if provider_factory is None and (
                    snapshot.schema.model_name != settings.embedding_model
                    or snapshot.schema.model_version
                    != settings.embedding_model_revision
                    or snapshot.schema.dim != DEFAULT_EMBEDDING_DIMENSION
                ):
                    raise VectorStoreSchemaError(
                        "embedding model/revision/dimension mismatch"
                    )
                provider = (
                    provider_factory()
                    if provider_factory
                    else SentenceTransformerEmbeddingProvider(
                        model_name=settings.embedding_model,
                        model_version=settings.embedding_model_revision,
                    )
                )
            return provider

        service = RetrievalService(
            settings,
            snapshot=snapshot,
            provider_factory=get_provider,
            logger=logger,
            reranker=reranker_factory(settings) if reranker_factory else None,
        )

        def run_query(
            query: EvaluationQuery, selected: RetrievalMode
        ) -> RetrievalResult:
            return service.run(query_id=query.query_id, text=query.query, mode=selected)

        mode_records = evaluate_queries(queries, run_query, mode=mode, k=k)
        if on_evaluated is not None:
            for record in mode_records:
                on_evaluated(record)
        records.extend(mode_records)
        summaries[mode.value] = aggregate(mode_records)
    config = settings.model_dump(mode="json")
    config.update(
        {
            "dataset_pin": DatasetPin.from_manifest(dataset.manifest).model_dump(),
            "selected_queries_sha256": canonical_sha256(
                [q.model_dump(mode="json") for q in queries]
            ),
            "split": split,
            "k": k,
            "modes": [m.value for m in selected_modes],
        }
    )
    return {
        "schema_version": REPORT_VERSION,
        "metrics_version": METRICS_VERSION,
        "succeeded": all(r.error is None for r in records),
        "dataset": dataset.manifest.model_dump(mode="json"),
        "configuration": config,
        "configuration_sha256": canonical_sha256(config),
        "index": {"schema": snapshot.schema.to_dict(), "sha256": index_hash},
        "environment": _environment(),
        "injected_components": {
            "embedding_provider": provider_factory is not None,
            "reranker": reranker_factory is not None,
        },
        "timing": {
            "snapshot_setup_ms": setup_ms,
            "policy": "Per-query elapsed time including first model load per mode, "
            "BM25 rebuilds and failures; excludes shared snapshot setup. "
            "Serial fixed order; no warmup. Not a warm-inference benchmark.",
        },
        "aggregates": summaries,
        "baseline_mode": "dense" if RetrievalMode.DENSE in selected_modes else None,
        "deltas_vs_dense": compare_to_dense(records),
        "per_query": [
            {
                **record.to_dict(),
                "missed_chunk_ids": sorted(
                    set(record.query.relevant_chunk_ids)
                    - {c.chunk.chunk_id for c in record.result.candidates[:k]}
                )
                if record.result and not record.error
                else list(record.query.relevant_chunk_ids),
            }
            for record in records
        ],
    }


def main(
    argv: Sequence[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    provider_factory: Callable[[], EmbeddingProvider] | None = None,
    reranker_factory: RerankerFactory | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument(
        "--dataset-pin", type=Path, help="Require this exact reviewed dataset revision"
    )
    parser.add_argument("--index", required=True, type=Path)
    parser.add_argument("--collection", default="default")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--split", choices=("dev", "test"), default="dev")
    parser.add_argument(
        "--mode", action="append", choices=[m.value for m in RetrievalMode]
    )
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--dense-top-k", type=int, default=None)
    parser.add_argument("--keyword-top-k", type=int, default=None)
    parser.add_argument("--rrf-k", type=int, default=None)
    parser.add_argument("--rerank-candidates", type=int, default=None)
    args = parser.parse_args(argv)
    output = stdout if stdout is not None else sys.stdout
    logger = logging.Logger("doc_grounded_rag.evaluation")
    handler = logging.StreamHandler(stderr if stderr is not None else sys.stderr)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    stage = "configuration"
    try:
        if args.output.exists():
            raise FileExistsError("output already exists; choose a new report path")
        overrides = {
            key: value
            for key, value in {
                "final_result_count": args.limit,
                "dense_top_k": args.dense_top_k,
                "keyword_top_k": args.keyword_top_k,
                "fusion_rrf_k": args.rrf_k,
                "rerank_candidate_count": args.rerank_candidates,
            }.items()
            if value is not None
        }
        settings = Settings(
            docs_dir=Path("."),
            vector_index_path=args.index,
            vector_collection_name=args.collection,
            **overrides,
        )
        logger.setLevel(settings.log_level)
        stage = "dataset"
        dataset = load_dataset(args.manifest)
        if args.dataset_pin is not None:
            DatasetPin.model_validate(read_json(args.dataset_pin)).verify(
                dataset.manifest
            )
        stage = "comparison"
        report = run_comparison(
            dataset,
            settings,
            split=args.split,
            k=args.k,
            modes=tuple(RetrievalMode(m) for m in args.mode)
            if args.mode
            else tuple(RetrievalMode),
            provider_factory=provider_factory,
            reranker_factory=reranker_factory,
            logger=logger,
        )
        stage = "report"
        serialized = (
            json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as handle:
            handle.write(serialized)
        print(
            json.dumps(
                {
                    "succeeded": report["succeeded"],
                    "report": str(args.output),
                    "aggregates": report["aggregates"],
                },
                sort_keys=True,
                allow_nan=False,
            ),
            file=output,
        )
        return 0 if report["succeeded"] else 1
    except Exception as exc:
        print(
            json.dumps(
                {
                    "succeeded": False,
                    "error": {
                        "stage": stage,
                        "type": type(exc).__name__,
                        "message": str(exc),
                    },
                },
                sort_keys=True,
            ),
            file=output,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
