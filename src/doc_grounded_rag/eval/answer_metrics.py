"""Reference overlap, evidence completeness and final-answer source checks."""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel

from doc_grounded_rag.contracts import AnswerWithCitations, Chunk, PackedContext
from doc_grounded_rag.eval.dataset import EvaluationQuery
from doc_grounded_rag.eval.faithfulness_checks import check_claims

AmbiguityOutcome = Literal[
    "supported_alternatives",
    "partial_alternatives",
    "no_supported_alternative",
    "abstained_for_review",
    "clarification_requested",
    "pipeline_error",
]


class AnswerScores(BaseModel):
    outcome: str
    reference_f1: float | None
    evidence_completeness: float | None
    claims: int
    uncited_claims: int
    unsupported_claims: int
    off_label_claims: int
    ambiguity_outcome: AmbiguityOutcome | None = None


def rejected_claim_counts(
    raw: str, evidence: Mapping[str, str]
) -> tuple[int, int, int]:
    """Count identifiable claims even when the strict reply schema rejected them."""
    try:
        payload = json.loads(raw)
    except ValueError:
        return 0, 0, 0
    rows = payload.get("claims") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        return 0, 0, 0
    claims = []
    uncited = 0
    for row in rows:
        text = row.get("text") if isinstance(row, dict) else None
        refs = row.get("citation_ids") if isinstance(row, dict) else None
        if not isinstance(refs, list) or not all(isinstance(ref, str) for ref in refs):
            refs = []
        uncited += not refs or not all(ref in evidence for ref in refs)
        claims.append((text if isinstance(text, str) else "", refs))
    return len(rows), uncited, len(check_claims(claims, evidence).flagged_claims)


def reference_f1(reference: str, observed: str) -> float:
    expected = Counter(re.findall(r"\w+", reference.casefold()))
    actual = Counter(re.findall(r"\w+", observed.casefold()))
    total = expected.total() + actual.total()
    return 2 * (expected & actual).total() / total if total else 0.0


def score_answer(
    query: EvaluationQuery,
    answer: AnswerWithCitations,
    context: PackedContext | None,
    chunks: Mapping[str, Chunk],
    *,
    clarification_requested: bool = False,
) -> AnswerScores:
    grounded = answer.status == "grounded_answer"
    if answer.status == "generation_error":
        outcome = "pipeline_error"
    elif grounded:
        outcome = "answered" if query.answerable else "false_answer"
    else:
        outcome = "false_abstention" if query.answerable else "correct_abstention"
    packed = {s.citation.citation_id: s for s in context.segments} if context else {}
    evidence = {ref: s.text for ref, s in packed.items()}
    valid: dict[str, str] = {}
    for citation in answer.citations:
        chunk = chunks.get(citation.chunk_id)
        segment = packed.get(citation.citation_id)
        if chunk is None or segment is None or citation != segment.citation:
            continue
        start, end = citation.char_start, citation.char_end
        if (
            start is not None
            and end is not None
            and chunk.char_start <= start < end <= chunk.char_end
            and (
                citation.doc_id,
                citation.page,
                citation.source_file,
                citation.chunk_index,
            )
            == (chunk.doc_id, chunk.page, chunk.source_file, chunk.chunk_index)
            and chunk.text[start - chunk.char_start : end - chunk.char_start]
            == segment.text
        ):
            valid[citation.citation_id] = chunk.chunk_id
    claims = [(c.text, c.citation_ids) for c in answer.claims]
    checks = check_claims(claims, evidence)
    uncited = {
        i
        for i, (_, refs) in enumerate(claims, 1)
        if not refs or not all(r in valid for r in refs)
    }
    off_label = sum(
        not any(valid.get(r) in query.relevant_chunk_ids for r in refs)
        for _, refs in claims
    )
    excerpts = {
        key: " ".join(value.casefold().split()) for key, value in query.evidence.items()
    }
    covered = {
        key
        for text, refs in claims
        for ref in refs
        if (key := valid.get(ref)) in excerpts
        and excerpts[key] in " ".join(text.casefold().split())
    }
    ambiguity_outcome: AmbiguityOutcome | None = None
    if query.category == "ambiguous":
        # A reference may span several sentences in the same source. Count each
        # interpretation only when all its labeled fragments have supported claims.
        supported: dict[str, list[str]] = {}
        for i, (text, refs) in enumerate(claims, 1):
            if i in uncited or i in checks.flagged_claims:
                continue
            for ref in refs:
                supported.setdefault(valid[ref], []).append(
                    " ".join(text.casefold().split())
                )
        alternatives = sum(
            all(
                any(part in quote for quote in supported.get(key, ()))
                for part in re.split(r"(?<=[.!?])\s+", excerpt)
            )
            for key, excerpt in excerpts.items()
        )
        if outcome == "pipeline_error":
            ambiguity_outcome = "pipeline_error"
        elif not grounded and clarification_requested:
            ambiguity_outcome = "clarification_requested"
        elif not grounded:
            ambiguity_outcome = "abstained_for_review"
        elif alternatives == len(excerpts) and not (
            off_label or checks.flagged_claims or uncited
        ):
            ambiguity_outcome = "supported_alternatives"
        elif alternatives:
            ambiguity_outcome = "partial_alternatives"
        else:
            ambiguity_outcome = "no_supported_alternative"
    return AnswerScores(
        outcome=outcome,
        reference_f1=(
            reference_f1(query.expected_answer, answer.answer_text) if grounded else 0.0
        )
        if query.answerable
        else None,
        evidence_completeness=len(covered) / len(excerpts) if excerpts else None,
        claims=len(claims),
        uncited_claims=len(uncited),
        unsupported_claims=len(uncited.union(checks.flagged_claims)),
        off_label_claims=off_label,
        ambiguity_outcome=ambiguity_outcome,
    )
