"""Score a frozen full-union profile once, retaining its actual reranker inputs."""

from __future__ import annotations

import argparse
import json
import logging
import os
from collections.abc import Sequence
from pathlib import Path
from statistics import fmean
from typing import Any

import psutil
from compare_host_profiles import BASE, hardware
from tune_retrieval import write_json

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts import RetrievalCandidate, RetrievalQuery
from doc_grounded_rag.eval.dataset import load_dataset
from doc_grounded_rag.eval.tuning import TuningMeasurement, held_out_gates
from doc_grounded_rag.pipeline.evaluate_retrieval import run_comparison
from doc_grounded_rag.rerank import CrossEncoderReranker


def summarize(report: dict[str, Any], budget: float) -> dict[str, Any]:
    pools = report["fused_inputs"]
    rows = []
    channel_recall: dict[str, list[float]] = {"dense": [], "keyword": [], "hybrid": []}
    hybrid = {
        r["query"]["query_id"]: r for r in report["per_query"] if r["mode"] == "hybrid"
    }
    for reranked in report["per_query"]:
        if reranked["mode"] != "hybrid_rerank":
            continue
        query = reranked["query"]
        qid = query["query_id"]
        labels = set(query["relevant_chunk_ids"])
        fused = pools.get(qid, [])
        for channel, recalls in channel_recall.items():
            hits = {
                c["chunk"]["chunk_id"]
                for c in fused
                if channel == "hybrid"
                or c["fusion_diagnostics"][channel + "_rank"] is not None
            }
            if labels:
                recalls.append(len(labels & hits) / len(labels))
        rows.append(
            {
                "query_id": qid,
                "reranked_ms": reranked["latency_ms"],
                "methods": {
                    r["mode"]: {
                        "ranked_ids": [
                            c["chunk"]["chunk_id"] for c in r["result"]["candidates"]
                        ],
                        "metrics": r["metrics"],
                    }
                    for r in (hybrid[qid], reranked)
                },
            }
        )
    aggregates = report["aggregates"]
    final = aggregates["hybrid_rerank"]
    baseline = aggregates["hybrid"]["metrics"]
    measurement = TuningMeasurement(
        recall=final["metrics"]["recall_at_k"],
        mrr=final["metrics"]["mrr"],
        ndcg=final["metrics"]["ndcg_at_k"],
        hybrid_mrr=baseline["mrr"],
        hybrid_ndcg=baseline["ndcg_at_k"],
        dense_candidate_recall=fmean(channel_recall["dense"]),
        keyword_candidate_recall=fmean(channel_recall["keyword"]),
        hybrid_candidate_recall=fmean(channel_recall["hybrid"]),
        p95_ms=final["latency_ms"]["p95"],
        failures=sum(v["failed"] for v in aggregates.values()),
    )
    return {
        "aggregates": aggregates,
        "candidate_recall": {k: fmean(v) for k, v in channel_recall.items()},
        "gates": held_out_gates(measurement, latency_budget_ms=budget),
        "latency_budget_ms": budget,
        "queries": rows,
        "dataset": report["dataset"],
        "index": report["index"],
        "configuration": report["configuration"],
        "environment": report["environment"],
        "torch_threads": report["torch_threads"],
    }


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
    # Earlier frozen profiles always used the original cross-encoder ordering.
    config = {"reranker_preserve_shared_first": False, **config}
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
    scored_pools: dict[str, Sequence[RetrievalCandidate]] = {}
    logger = logging.Logger("held-out", logging.ERROR)

    class ObservedReranker(CrossEncoderReranker):
        def rerank(
            self,
            query: RetrievalQuery,
            candidates: Sequence[RetrievalCandidate],
            limit: int | None = None,
        ) -> tuple[RetrievalCandidate, ...]:
            pools[query.query_id] = tuple(candidates)
            if settings.reranker_preserve_shared_first:
                # Retain every score to recover the control order from this one pass.
                scored = super().rerank(query, candidates)
                scored_pools[query.query_id] = scored
                return scored[:limit]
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
    if scored_pools:
        report["scored_pools"] = {
            qid: [c.to_dict() for c in candidates]
            for qid, candidates in scored_pools.items()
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
    summary = summarize(report, dev["effective_budget_ms"])
    write_json(args.output_dir / "summary.json", summary)
    if not all(summary["gates"].values()):
        raise SystemExit("Held-out gates failed. Inspect summary.json.")


if __name__ == "__main__":
    main()
