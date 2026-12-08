"""Measure shared first-place promotion on a saved full-union development run."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import fmean
from typing import Any

from tune_retrieval import write_json

from doc_grounded_rag.eval.retrieval_metrics import ranking_metrics


def replay(report: dict[str, Any]) -> dict[str, Any]:
    config = report["configuration"]
    if (
        not report["succeeded"]
        or config["split"] != "dev"
        or config["reranker_max_sequence_length"] != 96
        or config["rerank_candidate_count"]
        < config["dense_top_k"] + config["keyword_top_k"]
        or config["k"] != config["final_result_count"]
    ):
        raise ValueError(
            "Expected a successful 96-token, full-union development report"
        )
    by_query: dict[str, dict[str, list[str]]] = {}
    queries = {}
    for row in report["per_query"]:
        query = row["query"]
        qid = query["query_id"]
        if query["split"] != "dev":
            raise ValueError("Replay only accepts development questions")
        by_query.setdefault(qid, {})[row["mode"]] = [
            c["chunk"]["chunk_id"] for c in row["result"]["candidates"]
        ]
        queries[qid] = query

    rows = []
    metrics: list[dict[str, float]] = []
    for qid, modes in by_query.items():
        query = queries[qid]
        dense = modes["dense"]
        keyword = modes["keyword"]
        control = modes["hybrid_rerank"]
        shared = dense[0] if dense and dense[:1] == keyword[:1] else None
        if shared is not None and modes["hybrid"][:1] != [shared]:
            raise ValueError("Full-union hybrid ordering disagrees with channel ranks")
        candidate = (
            [shared, *(c for c in control if c != shared)][: config["k"]]
            if shared is not None
            else control
        )
        scored = ranking_metrics(
            candidate,
            query["relevant_chunk_ids"],
            k=config["k"],
            grades=query["graded_relevance"],
        )
        if scored is not None:
            metrics.append(scored.to_dict())
        rows.append(
            {
                "query_id": qid,
                "shared_first": shared,
                "control": control,
                "candidate": candidate,
                "relevant_ids": query["relevant_chunk_ids"],
                "metrics": scored.to_dict() if scored else None,
            }
        )
    means = {k: fmean(m[k] for m in metrics) for k in metrics[0]}
    means["mrr"] = means.pop("reciprocal_rank")
    return {
        "dataset": report["dataset"],
        "index": report["index"],
        "configuration": config,
        "environment": report["environment"],
        "hybrid": report["aggregates"]["hybrid"]["metrics"],
        "control": report["aggregates"]["hybrid_rerank"]["metrics"],
        "agreement": means,
        "queries": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("repeat", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    first, second = [
        replay(json.loads(path.read_text(encoding="utf-8")))
        for path in (args.report, args.repeat)
    ]
    if first != second:
        raise ValueError("The development replays differ")
    write_json(args.output, first)


if __name__ == "__main__":
    main()
