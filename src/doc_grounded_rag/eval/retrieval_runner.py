"""Evaluate a query callable without coupling metrics to models or index I/O."""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from statistics import pstdev

from doc_grounded_rag.contracts import RetrievalResult
from doc_grounded_rag.contracts.retrieval import RetrievalMode
from doc_grounded_rag.eval.dataset import EvaluationQuery
from doc_grounded_rag.eval.retrieval_metrics import (
    RankingMetrics,
    percentile,
    ranking_metrics,
)

QueryRunner = Callable[[EvaluationQuery, RetrievalMode], RetrievalResult]


@dataclass(frozen=True)
class QueryEvaluation:
    query: EvaluationQuery
    mode: RetrievalMode
    latency_ms: float
    result: RetrievalResult | None
    metrics: RankingMetrics | None
    error: dict[str, str] | None

    def to_dict(self) -> dict[str, object]:
        return {
            "query": self.query.model_dump(mode="json"),
            "mode": self.mode.value,
            "status": "failed"
            if self.error
            else "empty"
            if self.result is not None and not self.result.candidates
            else "ok",
            "latency_ms": self.latency_ms,
            "result": self.result.to_dict() if self.result is not None else None,
            "metrics": self.metrics.to_dict() if self.metrics is not None else None,
            "error": self.error,
        }


def evaluate_queries(
    queries: Sequence[EvaluationQuery],
    run_query: QueryRunner,
    *,
    mode: RetrievalMode,
    k: int,
    clock: Callable[[], float] = time.perf_counter,
) -> tuple[QueryEvaluation, ...]:
    if type(k) is not int or k < 1:
        raise ValueError("k must be a positive integer")
    records: list[QueryEvaluation] = []
    for query in queries:
        started = clock()
        result = None
        metrics = None
        error = None
        try:
            result = run_query(query, mode)
            if result.query.query_id != query.query_id:
                raise ValueError("returned query ID does not match evaluation query")
            if result.to_dict()["status"] == "fallback":
                raise ValueError("reranker fallback is not a valid reranked comparison")
            metrics = ranking_metrics(
                [c.chunk.chunk_id for c in result.candidates],
                query.relevant_chunk_ids,
                k=k,
                grades=query.graded_relevance,
            )
        except Exception as exc:
            error = {
                "type": type(exc).__name__,
                "message": str(exc),
                "stage": str(getattr(exc, "stage", "evaluation")),
            }
        records.append(
            QueryEvaluation(
                query, mode, (clock() - started) * 1000, result, metrics, error
            )
        )
    return tuple(records)


def aggregate(records: Sequence[QueryEvaluation]) -> dict[str, object]:
    answerable = [r for r in records if r.query.answerable]
    successful = [r for r in records if r.error is None]
    empty = [r for r in successful if r.result is not None and not r.result.candidates]
    names = ("precision_at_k", "recall_at_k", "reciprocal_rank", "ndcg_at_k")
    # Failed answerable queries contribute zero, preventing survivor-biased scores.
    means = {
        "mrr" if name == "reciprocal_rank" else name: (
            sum(r.metrics.to_dict()[name] if r.metrics else 0.0 for r in answerable)
            / len(answerable)
            if answerable
            else None
        )
        for name in names
    }
    latencies = [r.latency_ms for r in records]
    return {
        "queries": len(records),
        "succeeded": len(successful),
        "failed": len(records) - len(successful),
        "zero_results": len(empty),
        "answerable_queries": len(answerable),
        "no_answer_queries": len(records) - len(answerable),
        "answerable_zero_results": sum(r.query.answerable for r in empty),
        "no_answer_zero_results": sum(not r.query.answerable for r in empty),
        "no_answer_failures": sum(
            not r.query.answerable and r.error is not None for r in records
        ),
        "metrics": means,
        "metric_sd": {
            "mrr" if name == "reciprocal_rank" else name: pstdev(
                r.metrics.to_dict()[name] if r.metrics else 0.0 for r in answerable
            )
            if answerable
            else None
            for name in names
        },
        "latency_ms": {
            "p50": percentile(latencies, 0.5),
            "p95": percentile(latencies, 0.95),
            "p99": percentile(latencies, 0.99),
        },
    }


def compare_to_dense(records: Sequence[QueryEvaluation]) -> dict[str, object]:
    """Paired score differences with the same failure penalty as aggregate()."""
    baseline = {r.query.query_id: r for r in records if r.mode == RetrievalMode.DENSE}
    comparisons: dict[str, object] = {}
    names = ("precision_at_k", "recall_at_k", "reciprocal_rank", "ndcg_at_k")
    for mode in RetrievalMode:
        if mode == RetrievalMode.DENSE:
            continue
        differences: dict[str, dict[str, float]] = {}
        for record in records:
            base = baseline.get(record.query.query_id)
            if record.mode != mode or base is None or not record.query.answerable:
                continue
            differences[record.query.query_id] = {
                name: (record.metrics.to_dict()[name] if record.metrics else 0.0)
                - (base.metrics.to_dict()[name] if base.metrics else 0.0)
                for name in names
            }
        if differences:
            comparisons[mode.value] = {
                "per_query": differences,
                "mean_delta": {
                    "mrr" if name == "reciprocal_rank" else name: sum(
                        row[name] for row in differences.values()
                    )
                    / len(differences)
                    for name in names
                },
            }
    return comparisons
