"""Score a frozen full-union profile once, retaining its actual reranker inputs."""

from __future__ import annotations

import argparse
import json
import logging
import os
from collections.abc import Sequence
from pathlib import Path

import psutil
from compare_host_profiles import BASE, hardware
from tune_retrieval import write_json

from rag.config import Settings
from rag.contracts import RetrievalCandidate, RetrievalQuery
from rag.eval.dataset import load_dataset
from rag.pipeline.evaluate_retrieval import run_comparison
from rag.rerank import CrossEncoderReranker


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--development", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    dev = json.loads(args.development.read_text(encoding="utf-8"))
    if (
        not all(dev["development_gates"].values())
        or dev["host"]["hardware"] != hardware()
    ):
        raise ValueError("A passing development run on the designated host is required")
    for key in list(os.environ):
        if key.lower() in {
            *Settings.model_fields,
            "omp_num_threads",
            "mkl_num_threads",
        }:
            del os.environ[key]
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    dataset = load_dataset(args.manifest, chunks_path=BASE / "chunks.jsonl")
    config = next(t["configuration"] for t in dev["trials"] if t["arm"] == "candidate")
    settings = Settings.model_validate({k: config[k] for k in Settings.model_fields})
    if (
        dataset.manifest.corpus_sha256 != dev["dataset"]["corpus_sha256"]
        or settings.reranker_fallback_on_unavailable
        or settings.rerank_candidate_count
        < settings.dense_top_k + settings.keyword_top_k
    ):
        raise ValueError(
            "This validation requires the frozen corpus and a strict full union"
        )
    pools: dict[str, Sequence[RetrievalCandidate]] = {}
    logger = logging.Logger("held-out", logging.ERROR)

    class ObservedReranker(CrossEncoderReranker):
        def rerank(
            self,
            query: RetrievalQuery,
            candidates: Sequence[RetrievalCandidate],
            limit: int | None = None,
        ) -> tuple[RetrievalCandidate, ...]:
            pools[query.query_id] = tuple(candidates)
            return super().rerank(query, candidates, limit)

    args.output_dir.mkdir(parents=True, exist_ok=False)
    while (cpu := psutil.cpu_percent(interval=5)) > 15:
        pass
    write_json(
        args.output_dir / "start.json",
        {"cpu_percent": cpu, "dataset": dataset.manifest.dataset_id},
    )
    report = run_comparison(
        dataset,
        settings,
        split="test",
        k=settings.final_result_count,
        logger=logger,
        reranker_factory=lambda cfg: ObservedReranker(cfg, logger=logger),
    )
    report["fused_inputs"] = {
        qid: [c.to_dict() for c in candidates] for qid, candidates in pools.items()
    }
    import torch

    report["torch_threads"] = [torch.get_num_threads(), torch.get_num_interop_threads()]
    write_json(args.output_dir / "report.json", report)
    if (
        not report["succeeded"]
        or report["index"] != dev["index"]
        or report["environment"] != dev["environment"]
        or report["torch_threads"] != dev["torch_threads"]
        or report["configuration"] != {**config, "split": "test"}
    ):
        raise SystemExit("Validation failed. Inspect the recorded report.")


if __name__ == "__main__":
    main()
