# Grounded answers and citations

Sprint 4's output contract is `answer_with_citations.v1`. Each claim refers to one or more answer-local citation IDs. Each citation identifies a source document and chunk. A citation can support several claims, and separate citations can identify different spans in one chunk.

## Grounded answer example

This synthetic handbook example cites a passage on PDF viewer page 2.

```json
{
  "schema_version": "answer_with_citations.v1",
  "status": "grounded_answer",
  "answer_text": "Submit claims within 30 days.",
  "claims": [
    {"text": "Submit claims within 30 days.", "citation_ids": ["c1"]}
  ],
  "citations": [
    {
      "citation_id": "c1",
      "doc_id": "handbook",
      "chunk_id": "handbook-p1-s100-e129",
      "source_file": "handbook.pdf",
      "page": 1,
      "chunk_index": 4,
      "char_start": 100,
      "char_end": 129
    }
  ],
  "confidence": null,
  "grounded": true
}
```

Parse wire payloads with `AnswerWithCitations.model_validate_json(payload)`.
For a grounded answer, the displayed text consists of the ordered claim texts
with whitespace allowed between them. Validation rejects missing claim references,
duplicate citation IDs and unreferenced citations. Page and chunk index are
zero-based. Optional offsets are page-relative character positions in the indexed
text and describe a half-open range. Supply both endpoints or omit both.

| Status | Meaning |
| --- | --- |
| `grounded_answer` | Contains at least one cited claim. Confidence may be a finite number from 0 to 1, or null when unavailable. |
| `insufficient_evidence` | Retrieval provided too little support to answer. The text can explain the abstention. Claims and citations are empty and confidence is null. |
| `generation_error` | Generation failed. The text can describe the failure. Claims and citations are empty and confidence is null. |

The `grounded` flag remains available to readers and must agree with `status`.
To upgrade a legacy answer, recover its original evidence and link each claim
to the appropriate source. The older payload alone lacks document and chunk IDs.
`Citation.from_chunk()` copies provenance directly from a retrieved chunk.

## Pack evidence from a retrieval result

`rag.generate.pack_context` takes the candidates from `RetrievalService.run()`.
Supply the downstream tokenizer's character offsets and the budget available for
the evidence block. The caller reserves room for the query, instructions, model
special tokens and output. For a local fast tokenizer, already loaded as
`tokenizer`, the following packs up to five passages into 256 evidence tokens.

```python
from rag.generate import pack_context


def token_offsets(text):
    return tokenizer(
        text, add_special_tokens=False, truncation=False, return_offsets_mapping=True
    )["offset_mapping"]


context = pack_context(
    result.candidates, max_segments=5, token_budget=256, token_offsets=token_offsets
)
evidence_text = context.render()
citations = {s.citation.citation_id: s.citation for s in context.segments}
```

Selection uses three passes in rank order. First it takes the best chunk from
each document, then the best chunk from each remaining page, then the remaining
chunks. Ties use chunk ID, with unranked candidates last within rank ordering.
Repeated chunk IDs contribute once. Conflicting source records for the same ID
raise an error.

The token count covers the exact rendered text, including `[c1]` labels and
blank-line separators. On overflow, the packer tries a prefix at a token
boundary and tokenizes the result again. Each included prefix retains the
original page-relative start and an exclusive end at the last included
character plus one. A passage is skipped if its label and a nonblank excerpt
cannot fit. A zero budget produces empty context. `budget_limited` and a
warning record token-budget cuts and omissions; stopping at the requested
passage count alone leaves the flag false.

The no-op generator exercises answer serialization. The next sprint task uses
the evidence block and citation map to build the grounded prompt.
[Execution board](sprints/SPRINT_4_EXECUTION_BOARD.md)
