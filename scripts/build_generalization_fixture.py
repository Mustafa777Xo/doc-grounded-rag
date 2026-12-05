"""Rebuild the Sprint 7 corpus from the committed policy PDF.

Parses, normalizes and chunks the PDF exactly as CLI ingestion does. Writes
chunks.jsonl, and once the owner-approved questions.json exists, the queries
and manifest as well.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from doc_grounded_rag.chunking import ChunkingPolicy, ChunkSplitter
from doc_grounded_rag.eval.fixture import (
    chunk_records,
    label_queries,
    write_dataset,
    write_jsonl,
)
from doc_grounded_rag.ingest.normalize import TextNormalizer
from doc_grounded_rag.ingest.parser import PdfParser

FIXTURE = (
    Path(__file__).resolve().parents[1] / "tests/fixtures/evaluation/doi_telework_v1"
)
SOURCE_PDF = "doi-pb-25-01-telework-policy.pdf"
SOURCE_SHA256 = "f024bd743f46207b06b288e7de7084ee1df97aeba2bb100a9fef785bba3e99c9"


def build(source_dir: Path, output_dir: Path) -> None:
    pdf = source_dir / SOURCE_PDF
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError(f"{pdf} does not match the recorded source SHA-256")
    policy = ChunkingPolicy()
    document = TextNormalizer().normalize_document(PdfParser().parse(pdf))
    chunks = ChunkSplitter(policy).split_document(document)
    questions = source_dir / "questions.json"
    if not questions.exists():
        output_dir.mkdir(parents=True, exist_ok=True)
        write_jsonl(output_dir / "chunks.jsonl", chunk_records(chunks))
        return
    authored = json.loads(questions.read_text(encoding="utf-8"))
    write_dataset(
        output_dir,
        chunks=chunks,
        queries=label_queries(chunks, authored),
        policy=policy,
        dataset_id="doi-telework-queries.v1",
        corpus_id="doi-pb-25-01-telework.v1",
        description=(
            "U.S. Department of the Interior Personnel Bulletin 25-01 (Telework "
            "Policy), parsed from the committed public-domain PDF."
        ),
        label_provenance=(
            "Assistant-drafted from the extracted source text without retrieval "
            "or generation output; owner-reviewed and frozen before any run."
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=FIXTURE)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    build(args.source_dir, args.output_dir)
    print(f"Sprint 7 corpus written to {args.output_dir}")


if __name__ == "__main__":
    main()
