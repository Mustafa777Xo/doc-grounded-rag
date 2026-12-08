"""Rebuild fictional evaluation artifacts from authored pages and page-level labels."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from doc_grounded_rag.chunking import ChunkingPolicy, ChunkSplitter
from doc_grounded_rag.contracts import Document, ParsedPage
from doc_grounded_rag.eval.dataset import (
    EvaluationQuery,
    canonical_sha256,
    load_dataset,
)
from doc_grounded_rag.storage import ChunkRecord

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
    queries: list[EvaluationQuery] = []
    for question in authored:
        labels: dict[str, int] = {}
        evidence: dict[str, str] = {}
        for label in question["labels"]:
            matches = [
                c
                for c in chunks
                if c.page == label["page"] and label["quote"] in c.text
            ]
            if len(matches) != 1:
                raise ValueError(
                    f"{question['query_id']}: source label needs "
                    "exactly one matching chunk"
                )
            chunk_id = matches[0].chunk_id
            if chunk_id in labels:
                raise ValueError("duplicate source label")
            labels[chunk_id] = label["grade"]
            evidence[chunk_id] = label["quote"]
        payload = {key: value for key, value in question.items() if key != "labels"}
        payload.update(
            {
                "schema_version": "evaluation_query.v1",
                "relevant_chunk_ids": sorted(labels),
                "graded_relevance": labels,
                "evidence": evidence,
            }
        )
        queries.append(EvaluationQuery.model_validate_json(json.dumps(payload)))
    chunk_records = [ChunkRecord.from_chunk(chunk).to_dict() for chunk in chunks]
    query_records = [query.model_dump(mode="json") for query in queries]
    manifest = {
        "schema_version": "evaluation_dataset.v1",
        "dataset_id": "fictional-benefits-queries.v1",
        "corpus_id": source["corpus_id"],
        "description": (
            "Synthetic employee-benefits extracted-page fixture; "
            "not actual company policy or a PDF parsing benchmark."
        ),
        "label_provenance": (
            "Assistant-authored from source_pages.json and questions.json "
            "without retrieval output; human review pending."
        ),
        "chunks_file": "chunks.jsonl",
        "queries_file": "queries.jsonl",
        "corpus_sha256": canonical_sha256(chunk_records),
        "queries_sha256": canonical_sha256(query_records),
        "chunking": {
            "target_size": policy.target_size,
            "overlap": policy.overlap,
            "hard_max_size": policy.hard_max_size,
        },
        "split_counts": {
            split: sum(q.split == split for q in queries) for split in ("dev", "test")
        },
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, records in (
        ("chunks.jsonl", chunk_records),
        ("queries.jsonl", query_records),
    ):
        (output_dir / name).write_text(
            "".join(json.dumps(r, sort_keys=True) + "\n" for r in records),
            encoding="utf-8",
        )
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    load_dataset(output_dir / "manifest.json")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=FIXTURE)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    build(args.source_dir, args.output_dir)
    print(f"Validated evaluation fixture written to {args.output_dir}")


if __name__ == "__main__":
    main()
