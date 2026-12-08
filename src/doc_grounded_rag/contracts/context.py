from __future__ import annotations

from dataclasses import dataclass

from doc_grounded_rag.contracts.answer import Citation


@dataclass(frozen=True)
class PackedSegment:
    citation: Citation
    text: str

    def render(self) -> str:
        return f"[{self.citation.citation_id}] {self.text}"


@dataclass(frozen=True)
class PackedContext:
    segments: tuple[PackedSegment, ...]
    token_count: int
    token_budget: int
    budget_limited: bool

    def render(self) -> str:
        return "\n\n".join(segment.render() for segment in self.segments)
