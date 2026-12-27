from doc_grounded_rag.contracts import AnswerWithCitations, PackedContext
from doc_grounded_rag.contracts.answer import Claim


def map_citations(
    claims: tuple[Claim, ...], context: PackedContext
) -> AnswerWithCitations:
    """Resolve only cited IDs to their exact packed source spans."""
    refs = {ref for claim in claims for ref in claim.citation_ids}
    return AnswerWithCitations(
        status="grounded_answer",
        answer_text=" ".join(claim.text for claim in claims),
        claims=claims,
        citations=tuple(
            s.citation for s in context.segments if s.citation.citation_id in refs
        ),
    )
