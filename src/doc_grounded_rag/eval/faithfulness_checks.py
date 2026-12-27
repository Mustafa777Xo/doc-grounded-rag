"""Deterministic citation and verbatim sentence checks for strict generation."""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from doc_grounded_rag.generate.sentences import split_sentences


@dataclass(frozen=True)
class Faithfulness:
    claim_count: int
    citation_coverage: float | None
    supported_fraction: float | None
    flagged_claims: tuple[int, ...]


def check_claims(
    claims: Iterable[tuple[str, Sequence[str]]], evidence: Mapping[str, str]
) -> Faithfulness:
    sentences = {ref: set(split_sentences(text)) for ref, text in evidence.items()}
    # Same wording with a different quantity or an explicit negation is
    # ambiguous even when the proposed quote matches one source exactly.
    variants: dict[str, set[str]] = {}
    for passage in sentences.values():
        for sentence in passage:
            lower = sentence.casefold()
            skeleton = re.sub(r"\b\d+(?:[.,]\d+)*\b", "#", lower)
            skeleton = re.sub(r"\bnot\s+", "", skeleton)
            variants.setdefault(skeleton, set()).add(lower)
    disputed = {
        sentence for group in variants.values() if len(group) > 1 for sentence in group
    }
    count = covered = supported = 0
    flagged = []
    for count, (text, refs) in enumerate(claims, start=1):
        valid = bool(refs) and all(ref in evidence for ref in refs)
        covered += valid
        quote = " ".join(text.split())
        if (
            valid
            and quote.endswith((".", "!", "?"))
            and quote.casefold() not in disputed
            and all(quote in sentences[ref] for ref in refs)
        ):
            supported += 1
        else:
            flagged.append(count)
    return Faithfulness(
        count,
        covered / count if count else None,
        supported / count if count else None,
        tuple(flagged),
    )
