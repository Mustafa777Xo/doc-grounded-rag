import logging
import re
from dataclasses import replace

import pytest

from doc_grounded_rag.contracts import (
    Chunk,
    RetrievalCandidate,
    RetrieverSource,
    ScoreProvenance,
)
from doc_grounded_rag.generate import pack_context


def passage(
    key: str, doc: str, page: int, rank: int | None, text: str
) -> RetrievalCandidate:
    return RetrievalCandidate(
        chunk=Chunk(key, doc, f"{doc}.pdf", page, 7, 100, 100 + len(text), text),
        scores=ScoreProvenance(dense_score=0.5),
        sources=frozenset({RetrieverSource.DENSE}),
        rank=rank,
    )


def characters(text: str) -> list[tuple[int, int]]:
    return [(i, i + 1) for i in range(len(text))]


def test_diversity_then_rank_with_stable_ties_and_unique_chunks() -> None:
    candidates = [
        passage("a", "A", 0, 1, "best"),
        passage("b", "A", 0, 2, "same page"),
        passage("c", "A", 1, 3, "another page"),
        passage("d", "B", 0, 4, "other document"),
        passage("e", "B", 1, 3, "tied rank"),
    ]
    # At rank 3, c precedes e by ID. e is the first representative for B.
    inputs = [*candidates, replace(candidates[0], rank=9)]
    a = pack_context(inputs, max_segments=4, token_budget=200, token_offsets=characters)
    b = pack_context(
        inputs[::-1], max_segments=4, token_budget=200, token_offsets=characters
    )
    assert a == b
    assert [s.citation.chunk_id for s in a.segments] == ["a", "e", "c", "d"]
    assert [s.citation.citation_id for s in a.segments] == ["c1", "c2", "c3", "c4"]
    assert not a.budget_limited


def test_truncation_counts_labels_and_separators_and_preserves_unicode_span(
    caplog: pytest.LogCaptureFixture,
) -> None:
    a = passage("a", "A", 0, 1, "abc")
    b = passage("b", "B", 2, 2, "東🙂café")
    expected = "[c1] abc\n\n[c2] 東🙂"
    with caplog.at_level(logging.WARNING):
        context = pack_context(
            [a, b], max_segments=2, token_budget=len(expected), token_offsets=characters
        )
    assert context.render() == expected
    assert context.token_count == context.token_budget == len(expected)
    assert context.budget_limited
    clip = context.segments[1]
    assert clip.text == "東🙂"
    assert clip.citation.to_dict() == {
        "citation_id": "c2",
        "chunk_id": "b",
        "doc_id": "B",
        "source_file": "B.pdf",
        "page": 2,
        "chunk_index": 7,
        "char_start": 100,
        "char_end": 102,
    }
    assert b.chunk.text == "東🙂café"
    assert "shortened 1 passages, omitted 0" in caplog.text


@pytest.mark.parametrize("budget", [0, 1, 5])
def test_no_partial_label_or_empty_excerpt(budget: int) -> None:
    ctx = pack_context(
        [passage("x", "A", 0, 1, "x")],
        max_segments=1,
        token_budget=budget,
        token_offsets=characters,
    )
    assert (ctx.segments, ctx.render(), ctx.token_count, ctx.budget_limited) == (
        (),
        "",
        0,
        True,
    )


def test_exact_fit_and_empty_input() -> None:
    a = passage("a", "A", 0, 1, "word")
    ctx = pack_context([a], max_segments=1, token_budget=9, token_offsets=characters)
    assert ctx.token_count == 9 and not ctx.budget_limited
    empty = pack_context([], max_segments=1, token_budget=0, token_offsets=characters)
    assert empty.token_count == 0 and not empty.budget_limited


def test_recounts_changed_tokenization_after_prefix_cut() -> None:
    def offsets(text: str) -> list[tuple[int, int]]:
        # The tokenizer merges 'ab' only when followed by 'x'.
        return [m.span() for m in re.finditer(r"\[c1\] |ab(?=x)|.", text)]

    ctx = pack_context(
        [passage("a", "A", 0, 1, "abx")],
        max_segments=1,
        token_budget=2,
        token_offsets=offsets,
    )
    assert ctx.render() == "[c1] a"
    assert ctx.token_count == len(offsets(ctx.render())) == 2


def test_conflicting_chunk_ids_rejected() -> None:
    candidates = [passage("x", "A", 0, 1, "alpha"), passage("x", "B", 0, 2, "beta")]
    with pytest.raises(ValueError, match="conflicting source"):
        pack_context(
            candidates, max_segments=1, token_budget=10, token_offsets=characters
        )


@pytest.mark.parametrize(("limit", "budget"), [(0, 10), (2, -1), (True, 5), (1, False)])
def test_invalid_limits(limit: int, budget: int) -> None:
    with pytest.raises(ValueError):
        pack_context(
            [], max_segments=limit, token_budget=budget, token_offsets=characters
        )
