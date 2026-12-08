from __future__ import annotations

import json
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts.retrieval import RetrievalMode
from doc_grounded_rag.embed import (
    EmbeddingProvider,
    SentenceTransformerEmbeddingProvider,
)
from doc_grounded_rag.eval.dataset import canonical_sha256, load_dataset
from doc_grounded_rag.eval.retrieval_metrics import ranking_metrics
from doc_grounded_rag.index import SQLiteVectorStore
from doc_grounded_rag.index.vector_store import VectorIndexSnapshot
from doc_grounded_rag.lab.documents import (
    DocumentDataset,
    DocumentManifest,
    import_pdf,
    load_document,
)
from doc_grounded_rag.logging import current_run_id, run_scope
from doc_grounded_rag.pipeline.answer_service import AnswerReport, answer_retrieval
from doc_grounded_rag.pipeline.evaluate_retrieval import (
    _environment,
    validate_snapshot_chunks,
)
from doc_grounded_rag.pipeline.retrieval_service import RetrievalService
from doc_grounded_rag.rerank import CrossEncoderReranker, Reranker

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Budget = Annotated[int, Field(strict=True, ge=1, le=100)]


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RunRequest(Payload):
    generate_answer: bool = False
    query: Annotated[Text, Field(max_length=4000)]
    modes: list[RetrievalMode] = Field(min_length=1, max_length=4)
    dense_top_k: Budget = 20
    keyword_top_k: Budget = 20
    fusion_rrf_k: Annotated[int, Field(strict=True, ge=1, le=1000)] = 60
    rerank_candidate_count: Budget = 20
    final_result_count: Annotated[int, Field(strict=True, ge=1, le=20)] = 5

    @model_validator(mode="after")
    def unique_modes(self) -> RunRequest:
        if self.generate_answer and len(self.modes) != 1:
            raise ValueError("Choose one retrieval mode to generate an answer")
        if len(set(self.modes)) != len(self.modes):
            raise ValueError("Select each retrieval mode only once")
        return self


class ReviewRequest(Payload):
    query_id: Text
    dataset_sha256: Text
    review_status: Literal["accepted", "changes_requested", "uncertain", "pending"]
    reviewer: Annotated[Text, Field(max_length=200)]
    notes: str = Field(default="", max_length=10000)


class AssessmentRequest(Payload):
    run_id: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]
    reviewer: Annotated[Text, Field(max_length=200)]
    verdict: Literal["pass", "mixed", "fail", "blocked"]
    notes: Annotated[Text, Field(max_length=10000)]


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class LabService:
    def __init__(
        self,
        manifest: Path | DocumentDataset,
        settings: Settings,
        storage: Path,
        *,
        provider_factory: Callable[[], EmbeddingProvider] | None = None,
        reranker: Reranker | None = None,
    ) -> None:
        self.dataset = (
            load_dataset(manifest, allow_dev_only=True)
            if isinstance(manifest, Path)
            else manifest
        )
        self.settings = settings
        self.storage = storage
        self.dataset_hash = canonical_sha256(self.dataset.manifest.model_dump())
        self._provider_factory = provider_factory
        self._provider: EmbeddingProvider | None = None
        self._reranker = reranker or CrossEncoderReranker(
            settings.model_copy(update={"reranker_fallback_on_unavailable": False})
        )
        self._injected = provider_factory is not None or reranker is not None

    def _get_provider(self) -> EmbeddingProvider:
        if self._provider is None:
            self._provider = (
                self._provider_factory()
                if self._provider_factory
                else SentenceTransformerEmbeddingProvider(
                    model_name=self.settings.embedding_model,
                    model_version=self.settings.embedding_model_revision,
                )
            )
        return self._provider

    def import_document(self, name: str, content: bytes) -> DocumentManifest:
        return import_pdf(
            self.storage / "documents", name, content, self.settings, self._get_provider
        )

    def document_workspace(self, folder: Path) -> "LabService":
        settings = self.settings.model_copy(
            update={
                "vector_index_path": folder / "index.sqlite",
                "vector_collection_name": "uploaded",
            }
        )
        workspace = LabService(
            load_document(folder),
            settings,
            folder,
            provider_factory=self._get_provider,
            reranker=self._reranker,
        )
        workspace._injected = self._injected
        return workspace

    def _snapshot(self) -> VectorIndexSnapshot:
        snapshot = SQLiteVectorStore(
            self.settings.vector_index_path,
            collection_name=self.settings.vector_collection_name,
        ).read_snapshot()
        validate_snapshot_chunks(self.dataset.chunks, snapshot)
        return snapshot

    def _save(self, kind: str, record: dict[str, Any]) -> dict[str, Any]:
        directory = self.storage / kind
        directory.mkdir(parents=True, exist_ok=True)
        # The local HTTP server serializes writes. Persist their order across
        # restarts even when the wall clock ties or moves backwards.
        sequence = (
            max((r.get("sequence", 0) for r in self.records(kind)), default=0) + 1
        )
        record = {
            **record,
            "id": current_run_id() if kind == "runs" else uuid4().hex,
            "created_at": now(),
            "dataset_sha256": self.dataset_hash,
            "sequence": sequence,
        }
        # Exclusive append-only artifacts: reviews never rewrite source labels.
        temporary = directory / f"{record['id']}.tmp"
        try:
            with temporary.open("x", encoding="utf-8") as f:
                json.dump(record, f, ensure_ascii=False, indent=2, allow_nan=False)
                f.write("\n")
            temporary.rename(directory / f"{record['id']}.json")
        finally:
            temporary.unlink(missing_ok=True)
        return record

    def records(self, kind: str) -> list[dict[str, Any]]:
        records = [
            json.loads(path.read_text(encoding="utf-8"))
            for path in (self.storage / kind).glob("*.json")
        ]
        return sorted(
            [r for r in records if r["dataset_sha256"] == self.dataset_hash],
            # Legacy artifacts retain their original ordering before new writes.
            key=lambda r: (r.get("sequence", 0), r["created_at"], r["id"]),
        )

    def bootstrap(self) -> dict[str, Any]:
        error = None
        try:
            self._snapshot()
        except Exception as exc:
            error = str(exc)
        return {
            "manifest": self.dataset.manifest.model_dump(mode="json"),
            "dataset_sha256": self.dataset_hash,
            "queries": [q.model_dump(mode="json") for q in self.dataset.queries],
            "chunks": [c.to_dict() for c in self.dataset.chunks],
            "settings": self.settings.model_dump(mode="json"),
            "index_ready": error is None,
            "index_error": error,
            "reviews": self.records("reviews"),
            "assessments": self.records("assessments"),
        }

    @run_scope()
    def run(self, request: RunRequest) -> dict[str, Any]:
        overrides = request.model_dump(
            exclude={"query", "modes", "generate_answer"}, exclude_unset=True
        )
        settings = Settings.model_validate(
            {
                **self.settings.model_dump(),
                **overrides,
                "reranker_fallback_on_unavailable": False,
            }
        )
        snapshot = self._snapshot()
        label = next(
            (q for q in self.dataset.queries if q.query == request.query), None
        )
        service = RetrievalService(
            settings,
            snapshot=snapshot,
            provider_factory=self._get_provider,
            reranker=self._reranker,
        )
        rows = []
        answer = None
        for mode in request.modes:
            started = time.perf_counter()
            result = None
            metrics = None
            error = None
            try:
                result = service.run(
                    query_id=label.query_id if label else "manual",
                    text=request.query,
                    mode=mode,
                )
                if result.to_dict()["status"] == "fallback":
                    raise ValueError("Fallback cannot be scored as a reranked run")
                if label:
                    metrics = ranking_metrics(
                        [c.chunk.chunk_id for c in result.candidates],
                        label.relevant_chunk_ids,
                        k=settings.final_result_count,
                        grades=label.graded_relevance,
                    )
            except Exception as exc:
                error = {
                    "message": str(exc),
                    "stage": str(getattr(exc, "stage", "retrieval")),
                }
                if request.generate_answer:
                    answer = AnswerReport.failure(
                        label.query_id if label else "manual",
                        request.query,
                        settings.generation_model,
                        error["stage"],
                        exc,
                    )
            rows.append(
                {
                    "mode": mode.value,
                    "latency_ms": (time.perf_counter() - started) * 1000,
                    "result": result.to_dict() if result else None,
                    "metrics": metrics.to_dict() if metrics and not error else None,
                    "error": error,
                }
            )
            if request.generate_answer and error is None and result is not None:
                answer = answer_retrieval(result, settings)
        return self._save(
            "runs",
            {
                "schema_version": "lab_run.v1",
                "query": request.query,
                "label": label.model_dump(mode="json") if label else None,
                "settings": settings.model_dump(mode="json"),
                "manifest": self.dataset.manifest.model_dump(mode="json"),
                "index_sha256": canonical_sha256(
                    {
                        "schema": snapshot.schema.to_dict(),
                        "rows": [
                            {
                                "metadata": r.metadata.to_dict(),
                                "embedding": r.embedding.to_dict(),
                            }
                            for r in sorted(snapshot.rows, key=lambda r: r.row_id)
                        ],
                    }
                ),
                "environment": _environment(),
                "injected_components": self._injected,
                "timing_policy": "Serial interactive run; shared cached models, "
                "first load included. Not a controlled latency benchmark.",
                "rows": rows,
                **({"generation": answer.to_dict()} if answer is not None else {}),
            },
        )

    def review(self, request: ReviewRequest) -> dict[str, Any]:
        if request.dataset_sha256 != self.dataset_hash:
            raise ValueError("Dataset changed; reload before reviewing")
        if request.query_id not in {q.query_id for q in self.dataset.queries}:
            raise ValueError("Unknown query ID")
        return self._save("reviews", request.model_dump())

    def assess(self, request: AssessmentRequest) -> dict[str, Any]:
        path = self.storage / "runs" / f"{request.run_id}.json"
        if not path.is_file():
            raise ValueError("Run not found")
        run = json.loads(path.read_text(encoding="utf-8"))
        if run["dataset_sha256"] != self.dataset_hash:
            raise ValueError("Run belongs to a different dataset version")
        return self._save("assessments", request.model_dump())
