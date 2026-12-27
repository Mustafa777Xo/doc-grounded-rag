"""Split passage text into sentences and decide which ones can be quoted."""

import re

# Splitting here would cut a list item off its lead-in ("if: 1. The cost") or an
# abbreviation in half ("Pub. 544"). "Due by March 31." still ends a sentence.
_NOT_AN_END = re.compile(
    r"(?:^|[:;,•]\s|\b(?:and|or)\s)(?:\d{1,2}|[a-z]|[ivx]+)\.$"
    r"|(?:^|\s)(?:Pub|No|Sec|e\.g|i\.e|U\.S|etc|vs|Mr|Ms|Dr)\.$"
)
_CROSS_REFERENCE = re.compile(r"(?:But |Also,? )?see\b", re.I)
# A line whose only lowercase words are these is a title-case heading.
_HEADING_WORDS = frozenset(
    "a an and as at but by for from in nor not of on or the to with".split()
)
_MIN_WORDS, _MAX_WORDS = 3, 110


def split_sentences(text: str) -> list[str]:
    sentences: list[str] = []
    for part in re.split(r"(?<=[.!?])\s+", " ".join(text.split())):
        if sentences and _NOT_AN_END.search(sentences[-1]):
            sentences[-1] += " " + part
        else:
            sentences.append(part)
    return sentences


def is_quotable(sentence: str) -> bool:
    """Reject headings, questions, cross-references and clipped fragments."""
    words = re.findall(r"[^\W\d_]+", sentence)
    return (
        sentence.endswith((".", "!"))
        and _MIN_WORDS <= len(words) <= _MAX_WORDS
        and not words[0][0].islower()
        and not _CROSS_REFERENCE.match(sentence)
        and any(w[0].islower() and w not in _HEADING_WORDS for w in words)
    )
