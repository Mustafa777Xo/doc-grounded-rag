from __future__ import annotations

import json
from dataclasses import dataclass

from doc_grounded_rag.contracts.retrieval import RetrievalCandidate, RetrievalQuery


@dataclass(frozen=True)
class RetrievalResult:
    """Evidence handoff for generation; an empty result is successful retrieval."""

    query: RetrievalQuery
    candidates: tuple[RetrievalCandidate, ...]
    index_path: str
    collection_name: str
    embedding_model: str
    embedding_model_revision: str
    embedding_dim: int

    def to_dict(self) -> dict[str, object]:
        fallback = any(
            c.rerank_diagnostics is not None
            and c.rerank_diagnostics.status == "fallback"
            for c in self.candidates
        )
        return {
            "schema_version": "retrieval_result.v1",
            "succeeded": True,
            "status": "empty"
            if not self.candidates
            else "fallback"
            if fallback
            else "ok",
            "query": self.query.to_dict(),
            "index": {
                "path": self.index_path,
                "collection_name": self.collection_name,
                "embedding_model": self.embedding_model,
                "embedding_model_revision": self.embedding_model_revision,
                "embedding_dim": self.embedding_dim,
            },
            "candidates": [candidate.to_dict() for candidate in self.candidates],
        }

    def to_json(self) -> str:
        return json.dumps(
            self.to_dict(), sort_keys=True, separators=(",", ":"), allow_nan=False
        )
