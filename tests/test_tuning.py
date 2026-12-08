from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from doc_grounded_rag.eval.tuning import (
    TuningMeasurement,
    held_out_gates,
    quality_gates,
    selection_key,
)

BASELINE = TuningMeasurement(
    recall=0.9,
    mrr=0.8,
    ndcg=0.85,
    hybrid_mrr=0.7,
    hybrid_ndcg=0.75,
    dense_candidate_recall=0.95,
    keyword_candidate_recall=0.9,
    hybrid_candidate_recall=0.95,
    p95_ms=140,
    failures=0,
)


def test_measured_baseline_passes_without_inventing_quality_thresholds() -> None:
    assert all(quality_gates(BASELINE, BASELINE, latency_budget_ms=200).values())


@pytest.mark.parametrize(
    "field,value,gate",
    [
        ("hybrid_candidate_recall", 0.94, "candidate_recall_nonregression"),
        ("recall", 0.89, "final_recall_nonregression"),
        ("mrr", 0.79, "mrr_nonregression"),
        ("ndcg", 0.84, "ndcg_nonregression"),
        ("p95_ms", 201, "latency_within_budget"),
        ("failures", 1, "no_failures"),
    ],
)
def test_gate_rejects_a_specific_regression(field: str, value: Any, gate: str) -> None:
    changed = replace(BASELINE, **{field: value})
    assert not quality_gates(changed, BASELINE, latency_budget_ms=200)[gate]


def test_reranker_must_improve_mrr_or_ndcg_not_merely_tie() -> None:
    unchanged = replace(BASELINE, hybrid_mrr=0.8, hybrid_ndcg=0.85)
    assert not quality_gates(unchanged, BASELINE, latency_budget_ms=200)[
        "reranking_improves"
    ]
    improved_ndcg = replace(unchanged, ndcg=0.86)
    assert quality_gates(improved_ndcg, BASELINE, latency_budget_ms=200)[
        "reranking_improves"
    ]


@pytest.mark.parametrize(
    "field,value",
    [("mrr", float("nan")), ("ndcg", 1.1), ("p95_ms", -1), ("failures", -1)],
)
def test_invalid_measurements_fail(field: str, value: Any) -> None:
    with pytest.raises(ValueError):
        replace(BASELINE, **{field: value})


@pytest.mark.parametrize("budget", [0, -1, float("inf")])
def test_invalid_budget_fails(budget: float) -> None:
    with pytest.raises(ValueError):
        quality_gates(BASELINE, BASELINE, latency_budget_ms=budget)


def test_selection_prefers_retained_evidence_over_truncated_ndcg() -> None:
    full = replace(BASELINE, recall=1, ndcg=0.98)
    truncated = replace(BASELINE, recall=0.9, ndcg=1)
    assert selection_key(full, rerank_budget=10, channel_budget=15) < selection_key(
        truncated, rerank_budget=5, channel_budget=10
    )


def test_held_out_reranking_regression_blocks_promotion_even_with_full_recall() -> None:
    regressed = replace(
        BASELINE, recall=1, mrr=0.79, hybrid_mrr=0.8, ndcg=0.84, hybrid_ndcg=0.85
    )
    gates = held_out_gates(regressed, latency_budget_ms=200)
    assert not gates["reranking_improves"]
    assert all(value for key, value in gates.items() if key != "reranking_improves")
