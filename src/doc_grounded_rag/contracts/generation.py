"""The model points at evidence. The application owns the quotes and provenance."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class ModelReply(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    fact: str
    result: Literal["answered", "ambiguous", "missing"]
    sentences: tuple[int, ...]
    clarify: str
