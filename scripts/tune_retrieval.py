"""Measure a fixed development grid, freeze a choice, then evaluate held-out queries.

Requires a matching real-model index and cached pinned weights. All artifacts
are written to a new output directory; this script never edits application defaults.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
from dataclasses import asdict
from pathlib import Path
from typing import Any, cast

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts.retrieval import RetrievalMode
from doc_grounded_rag.eval.dataset import load_dataset
from doc_grounded_rag.eval.retrieval_metrics import percentile
from doc_grounded_rag.eval.tuning import (
    TuningMeasurement,
    held_out_gates,
    quality_gates,
    selection_key,
)
from doc_grounded_rag.pipeline.evaluate_retrieval import run_comparison

# Fixed before examining held-out results. Only development scores select a row.
GRID = (
    ("baseline", 20, 20, 60, 20, 5),
    ("compact", 10, 10, 60, 10, 5),
    ("narrow", 5, 5, 60, 5, 5),
    ("dense_heavy", 10, 5, 60, 10, 5),
    ("keyword_heavy", 5, 10, 60, 10, 5),
    ("rrf20", 10, 10, 20, 10, 5),
    ("rrf100", 10, 10, 100, 10, 5),
    ("top3", 10, 10, 60, 10, 3),
)


def write_json(path: Path, payload: object) -> None:
    with path.open("x", encoding="utf-8") as handle:
        handle.write(
            json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"
        )


def calibrated_latency_budget(baseline_p95_ms: float) -> int:
    if not math.isfinite(baseline_p95_ms) or baseline_p95_ms <= 0:
        raise ValueError("baseline p95 must be finite and positive")
    return (math.ceil(baseline_p95_ms / 100) + 1) * 100


def measurement(
    report: dict[str, Any], candidates: dict[str, Any]
) -> TuningMeasurement:
    if any(report["injected_components"].values()) or any(
        candidates["injected_components"].values()
    ):
        raise ValueError("tuning requires production model providers")
    summaries = report["aggregates"]
    final = summaries["hybrid_rerank"]["metrics"]
    hybrid = summaries["hybrid"]["metrics"]
    candidate = candidates["aggregates"]
    return TuningMeasurement(
        recall=final["recall_at_k"],
        mrr=final["mrr"],
        ndcg=final["ndcg_at_k"],
        hybrid_mrr=hybrid["mrr"],
        hybrid_ndcg=hybrid["ndcg_at_k"],
        dense_candidate_recall=candidate["dense"]["metrics"]["recall_at_k"],
        keyword_candidate_recall=candidate["keyword"]["metrics"]["recall_at_k"],
        hybrid_candidate_recall=candidate["hybrid"]["metrics"]["recall_at_k"],
        p95_ms=summaries["hybrid_rerank"]["latency_ms"]["p95"],
        failures=sum(s["failed"] for s in summaries.values())
        + sum(s["failed"] for s in candidate.values()),
    )


def query_changes(report: dict[str, Any]) -> list[dict[str, object]]:
    rows = {(r["mode"], r["query"]["query_id"]): r for r in report["per_query"]}
    changes = []
    for (mode, query_id), row in rows.items():
        if mode != "hybrid" or row["metrics"] is None:
            continue
        dense = rows[("dense", query_id)]
        reranked = rows[("hybrid_rerank", query_id)]
        if dense["metrics"] is None or reranked["metrics"] is None:
            continue
        delta_hybrid = row["metrics"]["ndcg_at_k"] - dense["metrics"]["ndcg_at_k"]
        delta_rerank = reranked["metrics"]["ndcg_at_k"] - row["metrics"]["ndcg_at_k"]
        if abs(delta_hybrid) > 1e-12 or abs(delta_rerank) > 1e-12:
            changes.append(
                {
                    "query_id": query_id,
                    "query": row["query"]["query"],
                    "hybrid_minus_dense_ndcg": delta_hybrid,
                    "rerank_minus_hybrid_ndcg": delta_rerank,
                    "ranked_ids": {
                        name: [
                            c["chunk"]["chunk_id"]
                            for c in rows[(name, query_id)]["result"]["candidates"]
                        ]
                        for name in ("dense", "keyword", "hybrid", "hybrid_rerank")
                    },
                }
            )
    return changes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--collection", default="benefits-v1")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    dataset = load_dataset(args.manifest)
    args.output_dir.mkdir(parents=True, exist_ok=False)
    logger = logging.Logger("tuning", level=logging.ERROR)
    measurements: list[TuningMeasurement] = []
    summaries: list[dict[str, Any]] = []
    reports: list[dict[str, Any]] = []
    index_hash: str | None = None

    def run(settings: Settings, split: str, candidates: bool = False) -> dict[str, Any]:
        nonlocal index_hash
        report = cast(
            dict[str, Any],
            run_comparison(
                dataset,
                settings,
                split=split,
                k=settings.final_result_count,
                modes=(RetrievalMode.DENSE, RetrievalMode.KEYWORD, RetrievalMode.HYBRID)
                if candidates
                else tuple(RetrievalMode),
                logger=logger,
            ),
        )
        if index_hash is not None and report["index"]["sha256"] != index_hash:
            raise ValueError("index changed between comparisons")
        index_hash = report["index"]["sha256"]
        if not report["succeeded"]:
            write_json(args.output_dir / "failed-run.json", report)
            raise RuntimeError("model evaluation failed; see failed-run.json")
        return report

    def settings_for(row: tuple[str, int, int, int, int, int]) -> Settings:
        _, dense, keyword, rrf, budget, final = row
        return Settings(  # type: ignore[call-arg]
            docs_dir=Path("."),
            vector_index_path=args.index,
            vector_collection_name=args.collection,
            _env_file=None,
            dense_top_k=dense,
            keyword_top_k=keyword,
            fusion_rrf_k=rrf,
            rerank_candidate_count=budget,
            final_result_count=final,
            reranker_fallback_on_unavailable=False,
        )

    for row in GRID:
        name = row[0]
        settings = settings_for(row)
        report = run(settings, "dev")
        write_json(args.output_dir / f"{name}-dev.json", report)
        candidate_settings = settings.model_copy(
            update={"final_result_count": settings.rerank_candidate_count}
        )
        candidates = run(candidate_settings, "dev", candidates=True)
        write_json(args.output_dir / f"{name}-candidates-dev.json", candidates)
        measured = measurement(report, candidates)
        measurements.append(measured)
        reports.append(report)
        summary = {
            "name": name,
            "parameters": {
                key: report["configuration"][key]
                for key in (
                    "dense_top_k",
                    "keyword_top_k",
                    "fusion_rrf_k",
                    "rerank_candidate_count",
                    "final_result_count",
                )
            },
            "measurement": asdict(measured),
            "aggregates": report["aggregates"],
            "query_changes": query_changes(report),
        }
        summaries.append(summary)
        print(json.dumps({"name": name, **asdict(measured)}), flush=True)

    baseline = measurements[0]
    # Round the observed baseline p95 up to the next 100 ms, with one extra
    # 100 ms bucket for normal local scheduler noise. Not a cross-host CI gate.
    latency_budget = calibrated_latency_budget(baseline.p95_ms)
    for summary, measured in zip(summaries, measurements, strict=True):
        summary["gates"] = quality_gates(
            measured, baseline, latency_budget_ms=latency_budget
        )
    eligible = [i for i, s in enumerate(summaries) if all(s["gates"].values())]
    if not eligible:
        write_json(
            args.output_dir / "selection.json",
            {"selected": None, "development": summaries},
        )
        raise RuntimeError("no measured configuration passes; do not change defaults")
    # Preserve the most evidence first when comparing different final cutoffs:
    # a smaller k can inflate nDCG while dropping required supporting chunks.
    selected = min(
        eligible,
        key=lambda i: (
            *selection_key(
                measurements[i],
                rerank_budget=GRID[i][4],
                channel_budget=GRID[i][1] + GRID[i][2],
            ),
            i,
        ),
    )
    choice = summaries[selected]
    # Persist the choice BEFORE looking at the test split. Test cannot reselect it.
    selection = {
        "selected": choice["name"],
        "parameters": choice["parameters"],
        "latency_budget_ms": latency_budget,
        "development": summaries,
    }
    write_json(args.output_dir / "selection.json", selection)
    settings = settings_for(GRID[selected])
    test = run(settings, "test")
    write_json(args.output_dir / "selected-test.json", test)
    test_candidates = run(
        settings.model_copy(
            update={"final_result_count": settings.rerank_candidate_count}
        ),
        "test",
        candidates=True,
    )
    write_json(args.output_dir / "selected-candidates-test.json", test_candidates)
    # Repeat the selected development run to check real-model order, metrics, timing.
    repeat = run(settings, "dev")
    write_json(args.output_dir / "selected-repeat-dev.json", repeat)
    deterministic = all(
        left["metrics"] == right["metrics"]
        and [c["chunk"]["chunk_id"] for c in left["result"]["candidates"]]
        == [c["chunk"]["chunk_id"] for c in right["result"]["candidates"]]
        for left, right in zip(
            reports[selected]["per_query"], repeat["per_query"], strict=True
        )
    )
    test_measurement = measurement(test, test_candidates)
    test_gates = held_out_gates(test_measurement, latency_budget_ms=latency_budget)
    summary = {
        "schema_version": "retrieval_tuning.v1",
        **selection,
        "dataset": reports[0]["dataset"],
        "index": reports[0]["index"],
        "environment": reports[0]["environment"],
        "model_configuration": {
            k: v
            for k, v in reports[0]["configuration"].items()
            if k.startswith(("embedding_", "reranker_"))
        },
        "selection_policy": (
            "Development quality nonregression, candidate recall, rerank gain, "
            "latency; highest recall then MRR/nDCG then smallest budgets. "
            "Held-out results never select configuration."
        ),
        "latency_policy": (
            "Baseline mixed cold/warm p95 rounded up to 100 ms plus one "
            "100 ms scheduler-noise bucket; host-specific."
        ),
        "real_model_ranking_and_metrics_repeatable": deterministic,
        "repeat_dev_aggregates": repeat["aggregates"],
        "held_out_aggregates": test["aggregates"],
        "held_out_measurement": asdict(test_measurement),
        "held_out_gates": test_gates,
        "quality_promotion_ready": deterministic and all(test_gates.values()),
        "held_out_query_changes": query_changes(test),
        "selected_post_first_query_p95_ms": percentile(
            [
                r["latency_ms"]
                for r in reports[selected]["per_query"]
                if r["mode"] == "hybrid_rerank"
            ][1:],
            0.95,
        ),
    }
    write_json(args.output_dir / "summary.json", summary)
    print(
        json.dumps(
            {
                "selected": choice["name"],
                "repeatable": deterministic,
                "summary": str(args.output_dir / "summary.json"),
            }
        ),
        flush=True,
    )
    return 0 if deterministic else 1


if __name__ == "__main__":
    raise SystemExit(main())
