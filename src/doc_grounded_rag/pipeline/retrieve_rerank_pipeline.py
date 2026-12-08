from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TextIO

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts import QueryFilters
from doc_grounded_rag.embed import EmbeddingProvider
from doc_grounded_rag.logging import JsonFormatter, StageError, new_correlation_id
from doc_grounded_rag.pipeline.retrieval_service import RetrievalService
from doc_grounded_rag.rerank import Reranker


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Retrieve and rerank evidence from an existing local index."
    )
    parser.add_argument("--query", required=True)
    parser.add_argument("--query-id", default=None)
    parser.add_argument("--index", type=Path, default=None)
    parser.add_argument("--collection", default=None)
    parser.add_argument("--doc-id", action="append", default=[])
    parser.add_argument("--source-file", action="append", default=[])
    parser.add_argument("--page", action="append", type=int, default=[])
    parser.add_argument("--dense-top-k", type=int, default=None)
    parser.add_argument("--keyword-top-k", type=int, default=None)
    parser.add_argument("--rrf-k", type=int, default=None)
    parser.add_argument("--rerank-candidates", type=int, default=None)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--strict-rerank",
        action="store_true",
        help="Fail if the cached reranker cannot load.",
    )
    return parser.parse_args(argv)


def main(
    argv: Sequence[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    provider_factory: Callable[[], EmbeddingProvider] | None = None,
    reranker: Reranker | None = None,
) -> int:
    args = _parse_args(argv)
    output = stdout if stdout is not None else sys.stdout
    query_id = args.query_id if args.query_id is not None else new_correlation_id()
    logger = logging.Logger("doc_grounded_rag.retrieve_cli")
    handler = logging.StreamHandler(stderr if stderr is not None else sys.stderr)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    stage = "configuration"
    try:
        overrides = {
            key: value
            for key, value in {
                "vector_index_path": args.index,
                "vector_collection_name": args.collection,
                "dense_top_k": args.dense_top_k,
                "keyword_top_k": args.keyword_top_k,
                "fusion_rrf_k": args.rrf_k,
                "rerank_candidate_count": args.rerank_candidates,
                "final_result_count": args.limit,
                "reranker_fallback_on_unavailable": False
                if args.strict_rerank
                else None,
            }.items()
            if value is not None
        }
        settings = Settings(docs_dir=Path("."), **overrides)
        logger.setLevel(settings.log_level)
        stage = "normalization"
        filters = QueryFilters(
            doc_ids=frozenset(args.doc_id),
            source_files=frozenset(args.source_file),
            pages=frozenset(args.page),
        )
        service = RetrievalService(
            settings,
            provider_factory=provider_factory,
            reranker=reranker,
            logger=logger,
        )
        result = service.run(query_id=query_id, text=args.query, filters=filters)
        print(result.to_json(), file=output)
        return 0
    except Exception as exc:
        if isinstance(exc, StageError):
            stage = exc.stage
        print(
            json.dumps(
                {
                    "schema_version": "retrieval_result.v1",
                    "succeeded": False,
                    "query_id": query_id,
                    "error": {"stage": stage, "message": str(exc)},
                },
                sort_keys=True,
                allow_nan=False,
            ),
            file=output,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
