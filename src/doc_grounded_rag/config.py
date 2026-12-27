from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    docs_dir: Path  # required — no default
    chunk_size: int = Field(default=512, gt=0)
    chunk_overlap: int = Field(default=64, ge=0)
    chunk_hard_max: int = Field(default=768, gt=0)
    chunk_output_path: Path = Path("data/processed/chunks/chunks.jsonl")
    chunk_write_mode: Literal["overwrite", "safe_append"] = "overwrite"
    embedding_model: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2",
        min_length=1,
    )
    embedding_model_revision: str = Field(
        default="c9745ed1d9f207416be6d2e6f8de32d1f16199bf",
        min_length=1,
    )
    embedding_batch_size: int = Field(default=32, gt=0)
    embedding_max_chars: int = Field(default=4096, gt=0)
    vector_index_path: Path = Path("data/index/vector_store.sqlite")
    vector_collection_name: str = Field(default="default", min_length=1)
    dense_top_k: int = Field(default=20, gt=0)
    keyword_top_k: int = Field(default=20, gt=0)
    fusion_rrf_k: int = Field(default=60, gt=0)
    rerank_candidate_count: int = Field(default=20, gt=0)
    reranker_preserve_shared_first: bool = False
    final_result_count: int = Field(default=5, gt=0)
    reranker_batch_size: int = Field(default=16, gt=0)
    reranker_query_aliases: dict[
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)],
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)],
    ] = Field(default_factory=dict)
    reranker_max_sequence_length: int = Field(default=512, ge=3, le=512)
    reranker_fallback_on_unavailable: bool = True
    reranker_model_revision: str = Field(
        default="c5ee24cb16019beea0893ab7796b1df96625c6b8",
        min_length=1,
    )
    reranker_model: str = Field(
        default="cross-encoder/ms-marco-MiniLM-L6-v2",
        min_length=1,
    )
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    generation_model: str = Field(default="rag-local", min_length=1)
    generation_port: int = Field(default=8080, ge=1, le=65535)
    generation_evidence_tokens: int = Field(default=1024, ge=0)
    generation_max_tokens: int = Field(default=512, ge=1)
    profile: Literal["dev", "test", "demo"] = "dev"
    embedding_timeout_seconds: float = Field(default=180, gt=0, allow_inf_nan=False)
    retrieval_timeout_seconds: float = Field(default=180, gt=0, allow_inf_nan=False)
    rerank_timeout_seconds: float = Field(default=180, gt=0, allow_inf_nan=False)
    generation_timeout_seconds: float = Field(default=180, gt=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def validate_chunking(self) -> Settings:
        if self.profile == "demo":
            self.reranker_fallback_on_unavailable = False
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be less than chunk_size")
        if self.chunk_size > self.chunk_hard_max:
            raise ValueError("chunk_size must be less than or equal to chunk_hard_max")
        if self.final_result_count > self.rerank_candidate_count:
            raise ValueError(
                "final_result_count must be less than or equal to "
                "rerank_candidate_count"
            )
        if self.rerank_candidate_count > self.dense_top_k + self.keyword_top_k:
            raise ValueError(
                "rerank_candidate_count must be less than or equal to "
                "dense_top_k + keyword_top_k"
            )
        return self


def load_config() -> Settings:
    return Settings()  # type: ignore[call-arg]
