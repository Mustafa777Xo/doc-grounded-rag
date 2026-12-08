"""The model supplies claim text and references. The application owns provenance."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator

from doc_grounded_rag.contracts.answer import Claim


class ModelReply(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    status: Literal["grounded_answer", "insufficient_evidence"]
    claims: tuple[Claim, ...]

    @model_validator(mode="after")
    def validate_claims(self) -> Self:
        if (self.status == "grounded_answer") != bool(self.claims):
            raise ValueError(
                "grounded answers require claims and abstentions require none"
            )
        return self
