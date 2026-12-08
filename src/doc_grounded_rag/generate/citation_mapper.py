from doc_grounded_rag.contracts import AnswerWithCitations, PackedContext
from doc_grounded_rag.contracts.generation import ModelReply


def map_citations(reply: ModelReply, context: PackedContext) -> AnswerWithCitations:
    """Resolve only cited IDs to their exact packed source spans."""
    refs = {ref for claim in reply.claims for ref in claim.citation_ids}
    citations = tuple(
        s.citation for s in context.segments if s.citation.citation_id in refs
    )
    return AnswerWithCitations(
        status=reply.status,
        answer_text=" ".join(claim.text for claim in reply.claims),
        claims=reply.claims,
        citations=citations,
    )
