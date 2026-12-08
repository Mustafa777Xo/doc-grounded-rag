from __future__ import annotations

import math

import pytest

from doc_grounded_rag.eval.retrieval_metrics import percentile, ranking_metrics


def test_hand_calculated_binary_ranking_and_mrr_beyond_k() -> None:
    result = ranking_metrics(["x", "a", "b"], ["a", "b"], k=2)
    assert result is not None
    assert result.precision_at_k == 0.5
    assert result.recall_at_k == 0.5
    assert result.reciprocal_rank == 0.5
    assert result.ndcg_at_k == pytest.approx(
        (1 / math.log2(3)) / (1 + 1 / math.log2(3))
    )
    result = ranking_metrics(["x", "a"], ["a"], k=1)
    assert result is not None
    assert result.recall_at_k == 0 and result.reciprocal_rank == 0.5


def test_graded_ndcg_uses_exponential_gain_and_ideal_ranking() -> None:
    result = ranking_metrics(["a", "b"], ["a", "b"], k=2, grades={"a": 1, "b": 3})
    assert result is not None
    assert result.ndcg_at_k == pytest.approx(
        (1 + 7 / math.log2(3)) / (7 + 1 / math.log2(3))
    )
    assert result.precision_at_k == result.recall_at_k == result.reciprocal_rank == 1


def test_short_list_uses_k_denominator_and_empty_results_are_zero() -> None:
    result = ranking_metrics(["a"], ["a"], k=5)
    assert result is not None
    assert result.precision_at_k == 0.2 and result.ndcg_at_k == 1
    empty = ranking_metrics([], ["a"], k=5)
    assert empty is not None and set(empty.to_dict().values()) == {0.0}


@pytest.mark.parametrize("ranked", [[], ["a"], ["x", "y"]])
def test_no_answer_has_undefined_ranking_metrics(ranked: list[str]) -> None:
    assert ranking_metrics(ranked, [], k=3) is None


@pytest.mark.parametrize("k", [0, -1, True, 1.5])
def test_rejects_invalid_cutoff(k: int) -> None:
    with pytest.raises(ValueError, match="positive integer"):
        ranking_metrics([], [], k=k)


@pytest.mark.parametrize("ranked,relevant", [(["a", "a"], ["a"]), (["a"], ["a", "a"])])
def test_duplicate_hits_or_labels_are_rejected(
    ranked: list[str], relevant: list[str]
) -> None:
    with pytest.raises(ValueError, match="unique"):
        ranking_metrics(ranked, relevant, k=5)


@pytest.mark.parametrize(
    "grades", [{}, {"a": 0}, {"a": 4}, {"a": True}, {"a": 1, "b": 2}]
)
def test_rejects_invalid_grades(grades: dict[str, int]) -> None:
    with pytest.raises(ValueError, match="grades"):
        ranking_metrics(["a"], ["a"], k=1, grades=grades)


def test_percentiles_interpolate_and_handle_single_or_empty_sample() -> None:
    assert percentile([40, 10, 30, 20], 0.5) == 25
    assert percentile([40, 10, 30, 20], 0.95) == pytest.approx(38.5)
    assert percentile([7], 0.99) == 7
    assert percentile([], 0.5) is None


@pytest.mark.parametrize(
    "values,q", [([float("nan")], 0.5), ([-1], 0.5), ([1], 1.1), ([1], -0.1)]
)
def test_invalid_latency_or_percentile_rejected(values: list[float], q: float) -> None:
    with pytest.raises(ValueError):
        percentile(values, q)
