from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal, cast

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    model_validator,
)

from doc_grounded_rag.chunking import ChunkIdGenerator, ChunkingPolicy
from doc_grounded_rag.contracts import Chunk
from doc_grounded_rag.retrieve.normalization import normalize_retrieval_text
from doc_grounded_rag.storage import ChunkRecord

NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
ChunkId = Annotated[
    str, StringConstraints(pattern=r"^.+-p[0-9]+-s[0-9]+-e[0-9]+-[0-9a-f]{12}$")
]
Grade = Annotated[int, Field(strict=True, ge=1, le=3)]


class DatasetValidationError(ValueError):
    """Invalid evaluation records, corpus references, or version fingerprints."""


class EvaluationQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: Literal["evaluation_query.v1"]
    query_id: NonBlank
    query: NonBlank
    category: Literal[
        "semantic", "exact_term", "acronym", "exception", "ambiguous", "no_answer"
    ]
    split: Literal["dev", "test"]
    group_id: NonBlank
    answerable: bool
    relevant_chunk_ids: tuple[ChunkId, ...]
    graded_relevance: dict[ChunkId, Grade] | None = None
    evidence: dict[ChunkId, NonBlank]
    expected_answer: NonBlank

    @model_validator(mode="after")
    def validate_labels(self) -> EvaluationQuery:
        ids = set(self.relevant_chunk_ids)
        if len(ids) != len(self.relevant_chunk_ids):
            raise ValueError("relevant_chunk_ids must be unique")
        if self.answerable != bool(ids):
            raise ValueError("answerable must agree with a non-empty relevance set")
        if (self.category == "no_answer") == self.answerable:
            raise ValueError("no_answer category must have answerable=false")
        if set(self.evidence) != ids:
            raise ValueError("evidence must cover exactly the relevant chunk IDs")
        if self.graded_relevance is not None:
            if set(self.graded_relevance) != ids:
                raise ValueError(
                    "graded_relevance must cover exactly the relevant chunk IDs"
                )
            if any(type(grade) is not int for grade in self.graded_relevance.values()):
                raise ValueError("relevance grades must be integers")
        return self


class DatasetManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: Literal["evaluation_dataset.v1"]
    dataset_id: NonBlank
    corpus_id: NonBlank
    description: NonBlank
    label_provenance: NonBlank
    chunks_file: NonBlank
    queries_file: NonBlank
    corpus_sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    queries_sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    chunking: dict[str, int]
    split_counts: dict[Literal["dev", "test"], int]

    @model_validator(mode="after")
    def validate_metadata(self, info: ValidationInfo) -> DatasetManifest:
        if set(self.chunking) != {"target_size", "overlap", "hard_max_size"}:
            raise ValueError("chunking must explicitly specify all three policy fields")
        ChunkingPolicy(**self.chunking)
        min_test = 0 if info.context and info.context.get("allow_dev_only") else 1
        if (
            set(self.split_counts) != {"dev", "test"}
            or self.split_counts["dev"] < 1
            or self.split_counts["test"] < min_test
        ):
            raise ValueError(
                f"dev requires at least 1 query and test at least {min_test}"
            )
        return self


@dataclass(frozen=True)
class EvaluationDataset:
    manifest: DatasetManifest
    chunks: tuple[Chunk, ...]
    queries: tuple[EvaluationQuery, ...]

    def verify_contents(self) -> None:
        corpus_hash = canonical_sha256(
            [ChunkRecord.from_chunk(c).to_dict() for c in self.chunks]
        )
        query_hash = canonical_sha256([q.model_dump(mode="json") for q in self.queries])
        if corpus_hash != self.manifest.corpus_sha256:
            raise DatasetValidationError(
                "corpus fingerprint mismatch; version and review changed source/chunks"
            )
        if query_hash != self.manifest.queries_sha256:
            raise DatasetValidationError(
                "query fingerprint mismatch; version and review changed labels"
            )
        counts = {
            split: sum(q.split == split for q in self.queries)
            for split in ("dev", "test")
        }
        if counts != self.manifest.split_counts:
            raise DatasetValidationError(
                "manifest split_counts do not match query records"
            )


class DatasetPin(BaseModel):
    """Content identity of a reviewed manifest, including its corpus and labels."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: Literal["evaluation_dataset_pin.v1"]
    dataset_id: NonBlank
    manifest_sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]

    @classmethod
    def from_manifest(cls, manifest: DatasetManifest) -> DatasetPin:
        return cls(
            schema_version="evaluation_dataset_pin.v1",
            dataset_id=manifest.dataset_id,
            manifest_sha256=canonical_sha256(manifest.model_dump(mode="json")),
        )

    def verify(self, manifest: DatasetManifest) -> None:
        if self != self.from_manifest(manifest):
            raise DatasetValidationError(
                f"dataset pin mismatch for {manifest.dataset_id!r}; "
                "use the manifest and labels from the pinned revision"
            )


def canonical_sha256(payload: object) -> str:
    """Hash logical JSON content independently of indentation and OS line endings."""
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise DatasetValidationError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def read_json(path: Path) -> object:
    try:
        return json.loads(
            path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object
        )
    except (OSError, ValueError) as exc:
        raise DatasetValidationError(f"{path}: {exc}") from exc


def _records(path: Path) -> tuple[dict[str, object], ...]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise DatasetValidationError(f"{path}: {exc}") from exc
    records: list[dict[str, object]] = []
    for number, line in enumerate(lines, start=1):
        try:
            record = json.loads(line, object_pairs_hook=_unique_object)
            if not isinstance(record, dict):
                raise ValueError("record must be a JSON object")
            records.append(cast(dict[str, object], record))
        except ValueError as exc:
            raise DatasetValidationError(f"{path}:{number}: {exc}") from exc
    if not records:
        raise DatasetValidationError(f"{path}: dataset file is empty")
    return tuple(records)


def load_queries(path: Path, chunks: Sequence[Chunk]) -> tuple[EvaluationQuery, ...]:
    corpus = {chunk.chunk_id: chunk for chunk in chunks}
    if len(corpus) != len(chunks):
        raise DatasetValidationError("corpus contains duplicate chunk IDs")
    generator = ChunkIdGenerator()
    for chunk in chunks:
        expected = generator.generate(
            doc_id=chunk.doc_id,
            page=chunk.page,
            char_start=chunk.char_start,
            char_end=chunk.char_end,
            text=chunk.text,
        )
        if expected != chunk.chunk_id:
            raise DatasetValidationError(
                f"corpus chunk ID does not match content: {chunk.chunk_id}"
            )
    queries: list[EvaluationQuery] = []
    seen_ids: set[str] = set()
    seen_text: set[str] = set()
    group_splits: dict[str, str] = {}
    for number, payload in enumerate(_records(path), start=1):
        try:
            query = EvaluationQuery.model_validate_json(json.dumps(payload))
            if query.query_id in seen_ids:
                raise ValueError(f"duplicate query_id {query.query_id!r}")
            normalized = normalize_retrieval_text(query.query)
            if normalized in seen_text:
                raise ValueError("duplicate normalized query text")
            if (
                query.group_id in group_splits
                and group_splits[query.group_id] != query.split
            ):
                raise ValueError("query group leaks across dev/test splits")
            for chunk_id in query.relevant_chunk_ids:
                if chunk_id not in corpus:
                    raise ValueError(f"unknown chunk ID {chunk_id!r}")
                if query.evidence[chunk_id] not in corpus[chunk_id].text:
                    raise ValueError(
                        f"evidence is not an exact substring of {chunk_id!r}"
                    )
            seen_ids.add(query.query_id)
            seen_text.add(normalized)
            group_splits[query.group_id] = query.split
            queries.append(query)
        except ValueError as exc:
            raise DatasetValidationError(f"{path}:{number}: {exc}") from exc
    return tuple(queries)


def _local_file(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    if Path(relative).is_absolute() or not path.is_relative_to(root.resolve()):
        raise DatasetValidationError(
            "manifest file paths must stay inside the dataset directory"
        )
    return path


def load_dataset(
    manifest_path: Path,
    *,
    chunks_path: Path | None = None,
    allow_dev_only: bool = False,
) -> EvaluationDataset:
    try:
        manifest = DatasetManifest.model_validate_json(
            json.dumps(read_json(manifest_path)),
            context={"allow_dev_only": allow_dev_only},
        )
        root = manifest_path.parent
        corpus_path = (
            chunks_path
            if chunks_path is not None
            else _local_file(root, manifest.chunks_file)
        )
        chunk_records = _records(corpus_path)
        parsed = []
        for number, record in enumerate(chunk_records, 1):
            try:
                parsed.append(ChunkRecord.from_dict(record).chunk)
            except (ValueError, RuntimeError) as exc:
                raise DatasetValidationError(f"{corpus_path}:{number}: {exc}") from exc
        chunks = tuple(parsed)
        queries = load_queries(_local_file(root, manifest.queries_file), chunks)
        dataset = EvaluationDataset(manifest=manifest, chunks=chunks, queries=queries)
        dataset.verify_contents()
        return dataset
    except (ValueError, RuntimeError) as exc:
        raise DatasetValidationError(f"{manifest_path}: {exc}") from exc


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate evaluation labels and versioned corpus references."
    )
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument(
        "--chunks",
        type=Path,
        help="Validate against an alternative current chunk artifact",
    )
    args = parser.parse_args(argv)
    try:
        dataset = load_dataset(args.manifest, chunks_path=args.chunks)
    except DatasetValidationError as exc:
        print(json.dumps({"succeeded": False, "error": str(exc)}, sort_keys=True))
        return 1
    print(
        json.dumps(
            {
                "succeeded": True,
                "dataset_id": dataset.manifest.dataset_id,
                "dataset_pin": DatasetPin.from_manifest(dataset.manifest).model_dump(),
                "corpus_id": dataset.manifest.corpus_id,
                "chunks": len(dataset.chunks),
                "queries": len(dataset.queries),
                "split_counts": dataset.manifest.split_counts,
                "no_answer_queries": sum(not q.answerable for q in dataset.queries),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
