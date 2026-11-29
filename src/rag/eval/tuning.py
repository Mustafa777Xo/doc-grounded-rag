"""Development-only selection rules; thresholds come from measured baselines."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class TuningMeasurement:
    recall: float
    mrr: float
    ndcg: float
    hybrid_mrr: float
    hybrid_ndcg: float
    dense_candidate_recall: float
    keyword_candidate_recall: float
    hybrid_candidate_recall: float
    p95_ms: float
    failures: int

    def __post_init__(self) -> None:
        quality = (
            self.recall,
            self.mrr,
            self.ndcg,
            self.hybrid_mrr,
            self.hybrid_ndcg,
            self.dense_candidate_recall,
            self.keyword_candidate_recall,
            self.hybrid_candidate_recall,
        )
        if any(not math.isfinite(v) or not 0 <= v <= 1 for v in quality):
            raise ValueError("quality metrics must be finite and between zero and one")
        if not math.isfinite(self.p95_ms) or self.p95_ms < 0 or self.failures < 0:
            raise ValueError("latency and failures must be nonnegative")


def quality_gates(
    measurement: TuningMeasurement,
    baseline: TuningMeasurement,
    *,
    latency_budget_ms: float,
) -> dict[str, bool]:
    if not math.isfinite(latency_budget_ms) or latency_budget_ms <= 0:
        raise ValueError("latency budget must be positive and finite")
    tolerance = 1e-12  # Floating-point arithmetic tolerance, not a quality allowance.
    return {
        "no_failures": measurement.failures == 0,
        "candidate_recall_nonregression": measurement.hybrid_candidate_recall
        + tolerance
        >= max(
            measurement.dense_candidate_recall, measurement.keyword_candidate_recall
        ),
        "reranking_improves": measurement.mrr > measurement.hybrid_mrr + tolerance
        or measurement.ndcg > measurement.hybrid_ndcg + tolerance,
        "final_recall_nonregression": measurement.recall + tolerance >= baseline.recall,
        "mrr_nonregression": measurement.mrr + tolerance >= baseline.mrr,
        "ndcg_nonregression": measurement.ndcg + tolerance >= baseline.ndcg,
        "latency_within_budget": measurement.p95_ms <= latency_budget_ms,
    }


def selection_key(
    measurement: TuningMeasurement,
    *,
    rerank_budget: int,
    channel_budget: int,
) -> tuple[float, float, float, int, int]:
    """Prefer evidence retention over a smaller cutoff's inflated ranking score."""
    return (
        -round(measurement.recall, 12),
        -round(measurement.mrr, 12),
        -round(measurement.ndcg, 12),
        rerank_budget,
        channel_budget,
    )


def held_out_gates(
    measurement: TuningMeasurement,
    *,
    latency_budget_ms: float,
) -> dict[str, bool]:
    checks = quality_gates(
        measurement, measurement, latency_budget_ms=latency_budget_ms
    )
    return {
        key: checks[key]
        for key in (
            "no_failures",
            "candidate_recall_nonregression",
            "reranking_improves",
            "latency_within_budget",
        )
    }
