"""Readiness checks and model prefetch for local retrieval and generation."""

import json
import os
from collections.abc import Callable
from http.client import HTTPConnection
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from huggingface_hub import snapshot_download, try_to_load_from_cache

from doc_grounded_rag.config import Settings
from doc_grounded_rag.embed.sentence_transformer import DEFAULT_EMBEDDING_DIMENSION
from doc_grounded_rag.index import SQLiteVectorStore
from doc_grounded_rag.logging import current_run_id

# Files the offline loaders read; prefetch downloads nothing else.
EMBEDDING_FILES = (
    "1_Pooling/config.json",
    "config.json",
    "config_sentence_transformers.json",
    "model.safetensors",
    "modules.json",
    "sentence_bert_config.json",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "vocab.txt",
)
RERANKER_FILES = (
    "config.json",
    "pytorch_model.bin",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "vocab.txt",
)


def prefetch(
    settings: Settings, download: Callable[..., str] = snapshot_download
) -> list[dict[str, str]]:
    """Download the configured embedding and reranker revisions into the cache."""
    return [
        {
            "model_id": model,
            "revision": revision,
            "path": download(
                repo_id=model,
                revision=revision,
                allow_patterns=list(files),
                # Avoid racing Hub symlink-capability detection on first Windows use.
                max_workers=1 if os.name == "nt" else 8,
            ),
        }
        for model, revision, files in (
            (
                settings.embedding_model,
                settings.embedding_model_revision,
                EMBEDDING_FILES,
            ),
            (settings.reranker_model, settings.reranker_model_revision, RERANKER_FILES),
        )
    ]


def _cache(model: str, revision: str, *, binary_only: bool) -> str:
    def cached(name: str) -> bool:
        path = try_to_load_from_cache(model, name, revision=revision)
        return isinstance(path, str) and Path(path).is_file()

    weights = (
        ["pytorch_model.bin"]
        if binary_only
        else ["model.safetensors", "pytorch_model.bin"]
    )
    if not (
        cached("config.json")
        and cached("tokenizer.json")
        and any(cached(w) for w in weights)
    ):
        raise ValueError(
            f"Missing pinned files for {model}@{revision}. Run `dgrag-ops prefetch`."
        )
    return f"Cached {model}@{revision[:8]}"


def _index(settings: Settings) -> str:
    snapshot = SQLiteVectorStore(
        settings.vector_index_path, collection_name=settings.vector_collection_name
    ).read_snapshot()
    if not snapshot.rows:
        raise ValueError("Empty collection. Index the source documents.")
    if (
        snapshot.schema.model_name,
        snapshot.schema.model_version,
        snapshot.schema.dim,
    ) != (
        settings.embedding_model,
        settings.embedding_model_revision,
        DEFAULT_EMBEDDING_DIMENSION,
    ):
        raise ValueError("Index and embedding model differ. Rebuild the collection.")
    return f"{settings.vector_collection_name} · {len(snapshot.rows)} chunks"


def _generator(settings: Settings) -> str:
    client = HTTPConnection("127.0.0.1", settings.generation_port, timeout=3)
    try:
        client.request("GET", "/v1/models")
        response = client.getresponse()
        if response.status != 200:
            raise ValueError(f"Model server returned HTTP {response.status}")
        models = json.loads(response.read())["data"]
        if not any(model["id"] == settings.generation_model for model in models):
            raise ValueError(
                f"Start the model server with alias {settings.generation_model}"
            )
        return f"{settings.generation_model} on port {settings.generation_port}"
    finally:
        client.close()


def _storage(directory: Path) -> str:
    directory.mkdir(exist_ok=True, parents=True)
    with NamedTemporaryFile(dir=directory) as file:
        file.write(b"ready")
        file.flush()
    return "Writable"


def readiness(settings: Settings, storage: Path | None) -> dict[str, Any]:
    probes: dict[str, Callable[[], str]] = {
        "index": lambda: _index(settings),
        "embedding": lambda: _cache(
            settings.embedding_model,
            settings.embedding_model_revision,
            binary_only=False,
        ),
        "reranker": lambda: _cache(
            settings.reranker_model, settings.reranker_model_revision, binary_only=True
        ),
        "generator": lambda: _generator(settings),
    }
    if storage is not None:
        probes["storage"] = lambda: _storage(storage)
    components = {}
    for name, probe in probes.items():
        try:
            components[name] = {"ready": True, "detail": probe()}
        except Exception as exc:
            components[name] = {"ready": False, "detail": str(exc)}
    failures = [key for key, value in components.items() if not value["ready"]]
    status = (
        "failed"
        if "index" in failures or "storage" in failures
        else "degraded"
        if failures
        else "ready"
    )
    return {
        "schema_version": "readiness.v1",
        "run_id": current_run_id(),
        "profile": settings.profile,
        "status": status,
        "components": components,
    }


def require_ready(report: dict[str, Any]) -> None:
    if report["status"] != "ready":
        raise ValueError(
            "Preflight failed. "
            + " | ".join(
                f"{name}: {component['detail']}"
                for name, component in report["components"].items()
                if not component["ready"]
            )
        )
