"""Run one development trial with the original or equal-weight rank ordering."""

from __future__ import annotations

import argparse
import json
import logging
import os
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts import RetrievalCandidate, RetrievalQuery
from doc_grounded_rag.eval.dataset import load_dataset
from doc_grounded_rag.pipeline.evaluate_retrieval import run_comparison
from doc_grounded_rag.rerank import CrossEncoderReranker


class MeanRankReranker:
    def __init__(self, cross_encoder: CrossEncoderReranker) -> None:
        self.cross_encoder = cross_encoder

    def rerank(
        self,
        query: RetrievalQuery,
        candidates: Sequence[RetrievalCandidate],
        limit: int | None = None,
    ) -> tuple[RetrievalCandidate, ...]:
        # Score the complete fused pool before applying the final result limit.
        scored = self.cross_encoder.rerank(query, candidates)
        hybrid_rank = {
            item.chunk.chunk_id: rank for rank, item in enumerate(candidates, start=1)
        }

        # Sorting the rank sum gives the same order as sorting the mean.
        def key(row: tuple[int, RetrievalCandidate]) -> tuple[int, int]:
            cross_rank, item = row
            original = hybrid_rank[item.chunk.chunk_id]
            return (original + cross_rank, original)

        blended = sorted(enumerate(scored, start=1), key=key)
        return tuple(
            replace(item, rank=rank)
            for rank, (_, item) in enumerate(blended[:limit], start=1)
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--collection", required=True)
    parser.add_argument("--ordering", choices=("original", "mean"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose an unused output path")
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    dataset = load_dataset(args.manifest, allow_dev_only=True)
    settings = Settings(
        docs_dir=Path("."),
        vector_index_path=args.index,
        vector_collection_name=args.collection,
        reranker_fallback_on_unavailable=False,
    )
    logger = logging.Logger("rank-comparison", logging.ERROR)
    report = run_comparison(
        dataset,
        settings,
        split="dev",
        k=settings.final_result_count,
        reranker_factory=(
            (lambda cfg: MeanRankReranker(CrossEncoderReranker(cfg, logger=logger)))
            if args.ordering == "mean"
            else None
        ),
        logger=logger,
    )
    from importlib import import_module

    torch = import_module("torch")
    report.update(
        ordering=args.ordering,
        torch_intraop_threads=torch.get_num_threads(),
        torch_interop_threads=torch.get_num_interop_threads(),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, allow_nan=False)
    if not report["succeeded"]:
        raise SystemExit("Query failures recorded in the report")


if __name__ == "__main__":
    main()
