"""Select reranked source passages within a tokenizer-specific evidence budget."""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import replace

from doc_grounded_rag.contracts.answer import Citation
from doc_grounded_rag.contracts.chunk import Chunk
from doc_grounded_rag.contracts.context import PackedContext, PackedSegment
from doc_grounded_rag.contracts.retrieval import RetrievalCandidate

TokenOffsets = Callable[[str], Sequence[tuple[int, int]]]


def _diverse_chunks(candidates: Sequence[RetrievalCandidate]) -> list[Chunk]:
    ranked = sorted(
        candidates, key=lambda c: (c.rank or float("inf"), c.chunk.chunk_id)
    )
    chunks: dict[str, Chunk] = {}
    documents: set[str] = set()
    pages: set[tuple[str, int]] = set()
    new_docs: list[Chunk] = []
    new_pages: list[Chunk] = []
    repeats: list[Chunk] = []
    for candidate in ranked:
        chunk = candidate.chunk
        if chunk.chunk_id in chunks:
            if chunks[chunk.chunk_id] != chunk:
                raise ValueError(f"conflicting source for chunk {chunk.chunk_id!r}")
            continue
        chunks[chunk.chunk_id] = chunk
        if not chunk.text.strip():
            continue
        page = (chunk.doc_id, chunk.page)
        if chunk.doc_id not in documents:
            new_docs.append(chunk)
        elif page not in pages:
            new_pages.append(chunk)
        else:
            repeats.append(chunk)
        documents.add(chunk.doc_id)
        pages.add(page)
    return new_docs + new_pages + repeats


def _fit_block(
    block: str, passage_start: int, budget: int, token_offsets: TokenOffsets
) -> tuple[str, int] | None:
    while budget > 0:
        offsets = token_offsets(block)
        if len(offsets) <= budget:
            return block, len(offsets)
        # Cutting a token can change how the prefix encodes. Recount the
        # complete block, shortening at least one character on each retry.
        end = min(offsets[budget - 1][1], len(block) - 1)
        if not block[passage_start:end].strip():
            break
        block = block[:end]
    return None


def pack_context(
    candidates: Sequence[RetrievalCandidate],
    *,
    max_segments: int,
    token_budget: int,
    token_offsets: TokenOffsets,
    logger: logging.Logger | None = None,
) -> PackedContext:
    """Count the evidence block with character offsets and no special tokens."""
    if type(max_segments) is not int or max_segments < 1:
        raise ValueError("max_segments must be a positive integer")
    if type(token_budget) is not int or token_budget < 0:
        raise ValueError("token_budget must be a nonnegative integer")
    segments: list[PackedSegment] = []
    rendered = ""
    used = 0
    truncated = 0
    omitted = 0
    for chunk in _diverse_chunks(candidates):
        if len(segments) == max_segments:
            break
        citation = Citation.from_chunk(f"c{len(segments) + 1}", chunk)
        segment = PackedSegment(citation, chunk.text)
        prefix = rendered + "\n\n" if segments else ""
        block = prefix + segment.render()
        start = len(block) - len(chunk.text)
        fit = _fit_block(block, start, token_budget, token_offsets)
        if fit is None:
            omitted += 1
            continue
        rendered, used = fit
        if len(rendered) < len(block):
            text = rendered[start:]
            clipped = replace(chunk, text=text, char_end=chunk.char_start + len(text))
            segment = PackedSegment(
                Citation.from_chunk(citation.citation_id, clipped), text
            )
            truncated += 1
        segments.append(segment)
    limited = bool(truncated or omitted)
    if limited:
        (logger or logging.getLogger(__name__)).warning(
            "Evidence budget %d tokens: used %d, shortened %d passages, omitted %d",
            token_budget,
            used,
            truncated,
            omitted,
            extra={"stage": "context_packing", "event": "context_budget_limited"},
        )
    return PackedContext(tuple(segments), used, token_budget, limited)
