from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from doc_grounded_rag.contracts.chunk import Chunk

NonBlank = Annotated[str, StringConstraints(min_length=1, pattern=r"\S")]
AnswerStatus = Literal["grounded_answer", "insufficient_evidence", "generation_error"]


class _Contract(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    def to_dict(self) -> dict[str, object]:
        return self.model_dump(mode="json")


class Citation(_Contract):
    citation_id: NonBlank
    chunk_id: NonBlank
    doc_id: NonBlank
    source_file: NonBlank
    page: int = Field(ge=0)
    chunk_index: int = Field(ge=0)
    char_start: int | None = Field(default=None, ge=0)
    char_end: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_span(self) -> Self:
        if (self.char_start is None) != (self.char_end is None):
            raise ValueError("citation offsets must be supplied together")
        if self.char_start is not None and self.char_end is not None:
            if self.char_end <= self.char_start:
                raise ValueError("citation span must be nonempty and half-open")
        return self

    @classmethod
    def from_chunk(cls, citation_id: str, chunk: Chunk) -> Self:
        return cls(
            citation_id=citation_id,
            chunk_id=chunk.chunk_id,
            doc_id=chunk.doc_id,
            source_file=chunk.source_file,
            page=chunk.page,
            chunk_index=chunk.chunk_index,
            char_start=chunk.char_start,
            char_end=chunk.char_end,
        )


class Claim(_Contract):
    text: NonBlank
    citation_ids: tuple[NonBlank, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_references(self) -> Self:
        if len(set(self.citation_ids)) != len(self.citation_ids):
            raise ValueError("duplicate citation reference in claim")
        return self


class AnswerWithCitations(_Contract):
    schema_version: Literal["answer_with_citations.v1"] = "answer_with_citations.v1"
    status: AnswerStatus
    answer_text: str
    claims: tuple[Claim, ...]
    citations: tuple[Citation, ...]
    confidence: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)
    # Preserve the Sprint 1 output field for consumers that only read this flag.
    grounded: bool = Field(
        default_factory=lambda data: data["status"] == "grounded_answer"
    )

    @model_validator(mode="after")
    def validate_answer(self) -> Self:
        if self.grounded != (self.status == "grounded_answer"):
            raise ValueError("grounded must agree with status")
        if not self.grounded:
            if self.claims or self.citations or self.confidence is not None:
                raise ValueError(
                    "a non-answer cannot carry claims, citations or answer confidence"
                )
            return self
        if not self.claims:
            raise ValueError("a grounded answer requires at least one cited claim")
        if self.answer_text.split() != " ".join(c.text for c in self.claims).split():
            raise ValueError("answer_text must consist of the ordered claim texts")
        ids = {c.citation_id for c in self.citations}
        if len(ids) != len(self.citations):
            raise ValueError("duplicate citation_id")
        if ids != {ref for claim in self.claims for ref in claim.citation_ids}:
            raise ValueError("claim references must match the supplied citation IDs")
        return self

    def to_json(self) -> str:
        return self.model_dump_json()
