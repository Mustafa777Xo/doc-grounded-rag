"""Turn page-and-quote question labels into a validated evaluation dataset."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from doc_grounded_rag.chunking import ChunkingPolicy
from doc_grounded_rag.contracts.chunk import Chunk
from doc_grounded_rag.eval.dataset import (
    DatasetManifest,
    EvaluationQuery,
    canonical_sha256,
    load_dataset,
)
from doc_grounded_rag.storage import ChunkRecord


def label_queries(
    chunks: Sequence[Chunk], authored: Sequence[Mapping[str, Any]]
) -> list[EvaluationQuery]:
    """Resolve each label's page and exact quote to the one chunk containing it."""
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
                raise ValueError(f"{question['query_id']}: duplicate source label")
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
    return queries


def chunk_records(chunks: Sequence[Chunk]) -> list[dict[str, object]]:
    return [ChunkRecord.from_chunk(chunk).to_dict() for chunk in chunks]


def write_jsonl(path: Path, records: Sequence[Mapping[str, object]]) -> None:
    path.write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in records),
        encoding="utf-8",
    )


def write_dataset(
    output_dir: Path,
    *,
    chunks: Sequence[Chunk],
    queries: Sequence[EvaluationQuery],
    policy: ChunkingPolicy,
    dataset_id: str,
    corpus_id: str,
    description: str,
    label_provenance: str,
) -> DatasetManifest:
    """Write chunks, queries and manifest, then load them back through validation."""
    records = chunk_records(chunks)
    query_records = [query.model_dump(mode="json") for query in queries]
    manifest = {
        "schema_version": "evaluation_dataset.v1",
        "dataset_id": dataset_id,
        "corpus_id": corpus_id,
        "description": description,
        "label_provenance": label_provenance,
        "chunks_file": "chunks.jsonl",
        "queries_file": "queries.jsonl",
        "corpus_sha256": canonical_sha256(records),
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
    write_jsonl(output_dir / "chunks.jsonl", records)
    write_jsonl(output_dir / "queries.jsonl", query_records)
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return load_dataset(output_dir / "manifest.json").manifest
