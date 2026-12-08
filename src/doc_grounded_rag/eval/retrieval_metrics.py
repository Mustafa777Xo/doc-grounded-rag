"""Ranking metrics with explicit cutoffs and empty-label semantics."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass

METRICS_VERSION = "retrieval_metrics.v1"


@dataclass(frozen=True)
class RankingMetrics:
    precision_at_k: float
    recall_at_k: float
    reciprocal_rank: float
    ndcg_at_k: float

    def to_dict(self) -> dict[str, float]:
        return asdict(self)


def ranking_metrics(
    ranked_ids: Sequence[str],
    relevant_ids: Sequence[str],
    *,
    k: int,
    grades: Mapping[str, int] | None = None,
) -> RankingMetrics | None:
    """Preserve ranked order; reject duplicates; no-answer metrics are undefined."""
    if type(k) is not int or k < 1:
        raise ValueError("k must be a positive integer")
    if len(set(ranked_ids)) != len(ranked_ids):
        raise ValueError("ranked IDs must be unique")
    relevant = set(relevant_ids)
    if len(relevant) != len(relevant_ids):
        raise ValueError("relevant IDs must be unique")
    if grades is not None and (
        set(grades) != relevant
        or any(type(g) is not int or not 1 <= g <= 3 for g in grades.values())
    ):
        raise ValueError("grades must cover relevant IDs with integers from 1 to 3")
    if not relevant:
        return None
    gains = {
        key: 2 ** (grades[key] if grades is not None else 1) - 1 for key in relevant
    }
    top = ranked_ids[:k]
    hits = len(set(top) & relevant)
    reciprocal_rank = next(
        (1.0 / rank for rank, key in enumerate(ranked_ids, 1) if key in relevant),
        0.0,
    )
    dcg = sum(
        gains.get(key, 0) / math.log2(rank + 1) for rank, key in enumerate(top, 1)
    )
    ideal = sum(
        gain / math.log2(rank + 1)
        for rank, gain in enumerate(sorted(gains.values(), reverse=True)[:k], 1)
    )
    return RankingMetrics(hits / k, hits / len(relevant), reciprocal_rank, dcg / ideal)


def percentile(values: Sequence[float], quantile: float) -> float | None:
    """Linear interpolation at (n - 1) * quantile; empty samples are undefined."""
    if not math.isfinite(quantile) or not 0 <= quantile <= 1:
        raise ValueError("quantile must be between zero and one")
    if any(not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("latencies must be finite and nonnegative")
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * quantile
    low, high = math.floor(position), math.ceil(position)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)
