"""Rebuild fictional evaluation artifacts from authored pages and page-level labels."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from doc_grounded_rag.chunking import ChunkingPolicy, ChunkSplitter
from doc_grounded_rag.contracts import Document, ParsedPage
from doc_grounded_rag.eval.fixture import label_queries, write_dataset

FIXTURE = Path(__file__).resolve().parents[1] / "tests/fixtures/evaluation/benefits_v1"


def build(source_dir: Path, output_dir: Path) -> None:
    source = json.loads((source_dir / "source_pages.json").read_text(encoding="utf-8"))
    authored = json.loads((source_dir / "questions.json").read_text(encoding="utf-8"))
    policy = ChunkingPolicy(target_size=512, overlap=64, hard_max_size=768)
    document = Document(
        doc_id=source["doc_id"],
        source_file=source["source_file"],
        source_path="synthetic://employee-benefits-v1",
        total_pages=len(source["pages"]),
        pages=tuple(
            ParsedPage(
                doc_id=source["doc_id"],
                source_file=source["source_file"],
                page_number=index,
                text=page["text"],
            )
            for index, page in enumerate(source["pages"])
        ),
    )
    chunks = ChunkSplitter(policy).split_document(document)
    write_dataset(
        output_dir,
        chunks=chunks,
        queries=label_queries(chunks, authored),
        policy=policy,
        dataset_id="fictional-benefits-queries.v1",
        corpus_id=source["corpus_id"],
        description=(
            "Synthetic employee-benefits extracted-page fixture; "
            "not actual company policy or a PDF parsing benchmark."
        ),
        label_provenance=(
            "Assistant-authored from source_pages.json and questions.json "
            "without retrieval output; human review pending."
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=FIXTURE)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    build(args.source_dir, args.output_dir)
    print(f"Validated evaluation fixture written to {args.output_dir}")


if __name__ == "__main__":
    main()
