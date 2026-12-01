"""Local, content-addressed workspaces for unlabeled PDFs."""

import hashlib
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
from typing import Literal

from pydantic import BaseModel

from rag.config import Settings
from rag.contracts import Chunk
from rag.embed import EmbeddingProvider
from rag.eval.dataset import EvaluationQuery
from rag.pipeline.embed_index_pipeline import (
    build_embed_index_pipeline,
    load_chunk_records,
)
from rag.pipeline.ingest import build_ingestion_pipeline

MAX_PDF_BYTES = 25 * 1024 * 1024
# Uploads pack whole sentences, merge blocks shorter than this into a neighbour,
# and drop passages that hold only running headers or footers.
UPLOAD_MIN_CHUNK_SIZE = 160
UPLOAD_CHUNKING = "sentences+min160+drop-repeated-lines.v1"
# Human and run records that survive a re-chunked rebuild of the same PDF.
PRESERVED_RECORDS = ("runs", "assessments", "reviews")


class DocumentManifest(BaseModel):
    schema_version: Literal["lab_document.v1"] = "lab_document.v1"
    dataset_id: str
    document_sha256: str
    pages: int
    label_provenance: str = "Unlabeled upload"
    # None marks a workspace built before upload chunking was versioned.
    chunking: str | None = None


@dataclass(frozen=True)
class DocumentDataset:
    manifest: DocumentManifest
    chunks: tuple[Chunk, ...]
    queries: tuple[EvaluationQuery, ...] = ()


def document_folder(root: Path, document_id: str) -> Path:
    if not re.fullmatch("[0-9a-f]{64}", document_id):
        raise ValueError("Invalid document ID")
    return root / document_id


def read_manifest(folder: Path) -> DocumentManifest:
    path = folder / "document.json"
    if not path.is_file():
        raise FileNotFoundError("This document is unavailable in this lab.")
    return DocumentManifest.model_validate_json(path.read_bytes())


def import_pdf(
    root: Path,
    name: str,
    content: bytes,
    settings: Settings,
    provider: Callable[[], EmbeddingProvider],
) -> DocumentManifest:
    if (
        not name.lower().endswith(".pdf")
        or len(name) > 150
        or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
        or PureWindowsPath(name).is_reserved()
    ):
        raise ValueError("Choose a PDF with a portable filename.")
    if not content.startswith(b"%PDF-"):
        raise ValueError("The selected file does not contain a PDF header.")
    digest = hashlib.sha256(content).hexdigest()
    target = document_folder(root, digest)
    existing = read_manifest(target) if target.is_dir() else None
    if existing is not None:
        if existing.chunking == UPLOAD_CHUNKING:
            return existing
        # Re-chunk under the original name so sources and links stay stable.
        name = existing.dataset_id
    root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp) / "workspace"
        sources = stage / "source"
        sources.mkdir(parents=True)
        pdf = sources / name
        pdf.write_bytes(content)
        chunks = stage / "chunks.jsonl"
        ingested = build_ingestion_pipeline(
            output_path=chunks,
            write_mode="overwrite",
            sentence_boundaries=True,
            min_chunk_size=UPLOAD_MIN_CHUNK_SIZE,
            drop_repeated_lines=True,
        ).run(pdf)
        if not ingested.succeeded:
            raise ValueError(ingested.documents[0].error or "PDF extraction failed.")
        if not ingested.chunks_produced:
            raise ValueError(
                "No extractable text. Choose a text-based PDF or run OCR first."
            )
        indexed = build_embed_index_pipeline(
            index_path=stage / "index.sqlite",
            collection_name="uploaded",
            settings=settings,
            provider=provider(),
        ).run(chunks)
        if not indexed.succeeded:
            raise ValueError(
                "Could not index the extracted passages. Check the embedding model."
            )
        manifest = DocumentManifest(
            dataset_id=name,
            document_sha256=digest,
            pages=ingested.pages_processed,
            chunking=UPLOAD_CHUNKING,
        )
        (stage / "document.json").write_text(
            manifest.model_dump_json(), encoding="utf-8"
        )
        if existing is not None:
            _replace_workspace(target, stage, Path(tmp) / "previous")
            return manifest
        try:
            stage.rename(target)
        except OSError:
            if not target.is_dir():
                raise
            return read_manifest(target)
        return manifest


def _replace_workspace(target: Path, stage: Path, previous: Path) -> None:
    """Swap in a re-chunked workspace, keeping saved runs and human records.

    Earlier runs keep their original passages and IDs as historical snapshots.
    """
    for name in PRESERVED_RECORDS:
        if (target / name).is_dir():
            shutil.copytree(target / name, stage / name)
    target.rename(previous)
    try:
        stage.rename(target)
    except OSError:
        previous.rename(target)
        raise


def load_document(folder: Path) -> DocumentDataset:
    return DocumentDataset(
        read_manifest(folder), load_chunk_records(folder / "chunks.jsonl")
    )
