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

The existing no-op generator exercises serialization and the retrieval handoff.
Evidence selection and checking whether a passage supports the claim belong to
later Sprint 4 tasks. [Execution board](sprints/SPRINT_4_EXECUTION_BOARD.md)
