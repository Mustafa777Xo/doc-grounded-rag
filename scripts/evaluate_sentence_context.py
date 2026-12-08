"""Evaluate cited sentence continuations on the final reranked results."""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from importlib import import_module
from pathlib import Path

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts import Chunk, RetrievalCandidate, RetrievalQuery
from doc_grounded_rag.eval.dataset import load_dataset
from doc_grounded_rag.pipeline.evaluate_retrieval import run_comparison
from doc_grounded_rag.rerank import CrossEncoderReranker


@dataclass(frozen=True)
class SourceSpan:
    chunk_id: str
    chunk_index: int
    doc_id: str
    source_file: str
    page: int
    char_start: int
    char_end: int
    text: str

    @classmethod
    def from_offset(cls, chunk: Chunk, offset: int = 0) -> SourceSpan:
        return cls(
            chunk.chunk_id,
            chunk.chunk_index,
            chunk.doc_id,
            chunk.source_file,
            chunk.page,
            chunk.char_start + offset,
            chunk.char_end,
            chunk.text[offset:],
        )


# Use at most the previous unfinished sentence or list item.
BOUNDARY = re.compile(r"(?<=[.!?])\s+|[■●•]\s*|(?:^|\n)\s*\d+\)\s*|\n\s*\n")


def preceding_fragments(chunks: Sequence[Chunk]) -> dict[str, SourceSpan]:
    by_index = {(c.doc_id, c.chunk_index): c for c in chunks}
    fragments = {}
    for chunk in chunks:
        prior = by_index.get((chunk.doc_id, chunk.chunk_index - 1))
        if (
            prior is None
            or prior.source_file != chunk.source_file
            or prior.page != chunk.page
            or chunk.char_start - prior.char_end != 1
            or not chunk.text[0].islower()
            or prior.text.rstrip().endswith((".", "?", "!", ":", ";"))
        ):
            continue
        start = 0
        for boundary in BOUNDARY.finditer(prior.text):
            start = boundary.end()
        if 0 < len(prior.text) - start <= 256:
            fragments[chunk.chunk_id] = SourceSpan.from_offset(prior, start)
    return fragments


def keyword_slot_five(
    scored: tuple[RetrievalCandidate, ...],
) -> tuple[RetrievalCandidate, ...]:
    selected = scored[:5]
    best_rank = 3
    replacement = None
    for candidate in scored[5:]:
        fusion = candidate.fusion_diagnostics
        if (
            fusion
            and fusion.keyword_rank is not None
            and fusion.keyword_rank < best_rank
        ):
            best_rank = fusion.keyword_rank
            replacement = candidate
    if replacement is None:
        return selected
    return (*selected[:4], replace(replacement, rank=5))


class CitedContextReranker:
    def __init__(
        self,
        scorer: CrossEncoderReranker,
        fragments: dict[str, SourceSpan],
        contexts: dict[str, list[list[SourceSpan]]],
        *,
        keyword_slot: bool = False,
        scored_pools: dict[str, tuple[RetrievalCandidate, ...]] | None = None,
    ) -> None:
        self.scorer = scorer
        self.fragments = fragments
        self.contexts = contexts
        self.keyword_slot = keyword_slot
        self.scored_pools = scored_pools

    def rerank(
        self,
        query: RetrievalQuery,
        candidates: Sequence[RetrievalCandidate],
        limit: int | None = None,
    ) -> tuple[RetrievalCandidate, ...]:
        if self.keyword_slot:
            if limit != 5:
                raise ValueError("The keyword slot experiment requires five results")
            scored = self.scorer.rerank(query, candidates)
            if self.scored_pools is not None:
                self.scored_pools[query.query_id] = scored
            ranked = keyword_slot_five(scored)
        else:
            ranked = self.scorer.rerank(query, candidates, limit=limit)
        evidence = []
        for candidate in ranked:
            anchor = SourceSpan.from_offset(candidate.chunk)
            prefix = self.fragments.get(anchor.chunk_id)
            evidence.append([prefix, anchor] if prefix else [anchor])
        self.contexts[query.query_id] = evidence
        return ranked


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--index", required=True, type=Path)
    parser.add_argument("--collection", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--keyword-slot", action="store_true")
    parser.add_argument("--split", choices=("dev", "test"), default="dev")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose an unused output path")
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    dataset = load_dataset(args.manifest, allow_dev_only=True)
    settings = Settings(
        docs_dir=Path("."),
        vector_index_path=args.index,
        vector_collection_name=args.collection,
        reranker_fallback_on_unavailable=False,
    )
    logger = logging.Logger("sentence-context", logging.ERROR)
    started = time.perf_counter()
    fragments = preceding_fragments(dataset.chunks)
    setup_ms = 1000 * (time.perf_counter() - started)
    contexts: dict[str, list[list[SourceSpan]]] = {}
    scored_pools: dict[str, tuple[RetrievalCandidate, ...]] = {}
    report = run_comparison(
        dataset,
        settings,
        split=args.split,
        k=settings.final_result_count,
        reranker_factory=lambda cfg: CitedContextReranker(
            CrossEncoderReranker(cfg, logger=logger),
            fragments,
            contexts,
            keyword_slot=args.keyword_slot,
            scored_pools=scored_pools if args.split == "test" else None,
        ),
        logger=logger,
    )
    torch = import_module("torch")
    if scored_pools:
        report["cross_encoder_pools"] = {
            qid: [c.to_dict() for c in pool] for qid, pool in scored_pools.items()
        }
    report.update(
        keyword_slot=args.keyword_slot,
        fragment_lookup_setup_ms=setup_ms,
        eligible_boundaries=len(fragments),
        torch_intraop_threads=torch.get_num_threads(),
        torch_interop_threads=torch.get_num_interop_threads(),
        cited_context={
            qid: [[asdict(span) for span in group] for group in groups]
            for qid, groups in contexts.items()
        },
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, allow_nan=False)
    if not report["succeeded"]:
        raise SystemExit("Query failures recorded in report")


if __name__ == "__main__":
    main()
