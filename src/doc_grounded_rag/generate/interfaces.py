from __future__ import annotations

from typing import Protocol, Sequence

from doc_grounded_rag.contracts.answer import AnswerWithCitations, Citation, Claim
from doc_grounded_rag.contracts.retrieval import RetrievalCandidate, RetrievalQuery


class Generator(Protocol):
    def generate(
        self, query: RetrievalQuery, context: Sequence[RetrievalCandidate]
    ) -> AnswerWithCitations: ...


class NoOpGenerator:
    def generate(
        self, query: RetrievalQuery, context: Sequence[RetrievalCandidate]
    ) -> AnswerWithCitations:
        if not context:
            return AnswerWithCitations(
                answer_text="The answer is not available in the provided documents.",
                citations=(),
                status="insufficient_evidence",
                claims=(),
            )
        citation = Citation.from_chunk("c1", context[0].chunk)
        text = f"No-op grounded answer for query: {query.original_text}"
        return AnswerWithCitations(
            answer_text=text,
            citations=(citation,),
            status="grounded_answer",
            claims=(Claim(text=text, citation_ids=(citation.citation_id,)),),
        )
