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

`doc_grounded_rag.generate.pack_context` takes the candidates from `RetrievalService.run()`.
Supply the downstream tokenizer's character offsets and the budget available for
the evidence block. The caller reserves room for the query, instructions, model
special tokens and output. For a local fast tokenizer, already loaded as
`tokenizer`, the following packs up to five passages into 256 evidence tokens.

```python
from doc_grounded_rag.generate import pack_context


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

## Build the grounded prompt

Pass the retrieval query and packed context to `build_grounded_prompt`. Its
`system` message contains the grounding instructions and reply format. Its
`user` message encodes the question and the passages, one sentence per line.
Every sentence that may be quoted carries a number, and `prompt.quotes` maps
that number to the exact text and its citation ID. Headings, questions, "See …"
cross-references and clipped fragments stay in the passage as context but get
no number, so they cannot be published. List items stay attached to their
lead-in. Text repeated by overlapping passages is numbered once.

```python
from doc_grounded_rag.generate import AnswerStyle, build_grounded_prompt

prompt = build_grounded_prompt(result.query, context, style=AnswerStyle.CONCISE)
messages = [
    {"role": "system", "content": prompt.system},
    {"role": "user", "content": prompt.user},
]
```

Concise style asks for the fewest sentences and allows three. Detailed style
allows six. When allocating a model window, count the complete messages with
the provider's chat template and the reserved reply budget.

For the handbook example above, this is a valid model reply:

```json
{"fact":"Claims are due within 30 days.","result":"answered","sentences":[1],"clarify":""}
```

| Field | Meaning |
| --- | --- |
| `fact` | The model's own short statement of the answer. It is checked against the quotes and never published. |
| `result` | `answered`, `ambiguous` (the question does not say which case it means) or `missing` |
| `sentences` | Numbers of the sentences that state the fact |
| `clarify` | For `ambiguous`, the question to ask the user |

`prompt.response_schema` constrains the server to this shape and to existing
sentence numbers. `prompt.validate_reply(raw_json)` checks both again.

## Generate a structured reply

Start a local chat server with an instruction-tuned model that supports system
messages. For example, with llama.cpp installed and a GGUF file already on disk,
replace the path below with your model's path. The alias must match the name
passed to Python. [llama.cpp server guide](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)

```sh
llama-server -m path/to/model.gguf --alias rag-local --host 127.0.0.1 --port 8080
```

Using the prompt built above, request a reply and inspect it.

```python
from doc_grounded_rag.generate import LocalChatProvider, generate_reply

provider = LocalChatProvider(model="rag-local", port=8080, max_tokens=512)
reply = generate_reply(prompt, provider, timeout_seconds=60, max_attempts=2)
print(reply.model_dump_json(indent=2))
```

The local adapter posts a single system/user turn to `/v1/chat/completions`
on IPv4 loopback. The timeout applies to each blocking socket operation.
The attempt count includes the initial request. Timeouts, connection errors
and HTTP 408, 429, 502, 503 and 504 can trigger another attempt.

| Outcome | What the caller receives |
| --- | --- |
| Answer, clarification or explicit abstention | A validated `ModelReply` |
| Timeout on the last attempt | `GenerationTimeout` |
| Unavailable server, rejected request or invalid chat envelope | `ProviderError` |
| Truncated completion, invalid reply JSON or unknown sentence number | `InvalidModelReply` |

Tests can inject a `CompletionProvider` that returns a fixed reply string.
It goes through the same validation as the local server.

## Run the answer pipeline

[`scripts/start.py`](lab.md#start-with-one-command) downloads the pinned model
and llama.cpp build and runs the server while the app is open. To set them up
yourself, install llama.cpp for your OS and download the answer model. The recorded
results use build `b12857` and Qwen3-4B-Instruct-2507 Q4_K_M (Apache-2.0,
2.5 GB), revision `a06e946bb6b655725eafa393f4a9745d460374c9`, SHA-256
`3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597`. Keep these
files outside Git.
[llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases)
· [Model files](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/tree/a06e946bb6b655725eafa393f4a9745d460374c9)

Models that cannot follow the numbered-sentence task fail safely but are not
useful. The earlier Qwen2.5-1.5B model withholds most answers with this prompt
([measurements](benchmarks/answer-stage/README.md)).

Use the server command in the README with a 4096-token context. The pipeline
uses the server's `/tokenize` endpoint to budget the evidence, then requests
a JSON chat response. Adjust `GENERATION_EVIDENCE_TOKENS` and
`GENERATION_MAX_TOKENS` to leave room for the question, chat template and
instructions. Configure `GENERATION_MODEL` and `GENERATION_PORT` in the
environment or local `.env` for the lab. The CLI also accepts `--model` and
`--port`. The retrieval index must match the configured embedding model.

```sh
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.answer_pipeline --index data/eval/benefits.sqlite --collection benefits-v1 --query "What is the minimum weekly schedule for employee medical eligibility?"
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.answer_pipeline --index data/eval/benefits.sqlite --collection benefits-v1 --batch questions.txt
```

Batch input is UTF-8 plain text with one question per line. Blank lines are
ignored. Output is JSON Lines in input order. Command exit status is 1 if any
question fails and 0 when every question produces an answer or abstention.
Each record contains the final `answer`, exact packed `context`, parsed
`proposed_reply` when available, the guardrail reason or error stage, citation
count, abstention flag, and elapsed answer-stage milliseconds. Input and output
token counts come from the chat response and are null when unavailable.

### Strict grounding and interpretation

The model only points at evidence. The application publishes the numbered
sentences themselves, so a published answer is always exact source text with
the citation of the passage it came from.

Before publishing, the application checks that the chosen sentences carry the
stated `fact`. Every figure in the fact that the question did not supply must
appear in them, and the wording must overlap. A small model sometimes states
the right fact and points one sentence off, so if the check fails, the single
sentence that best carries the fact is used instead, under a stricter overlap.
If none does, the answer is withheld as `unsupported_claim`. This also withholds
facts whose only source sentence was cut at a passage boundary.

A quote is also withheld when another packed sentence has otherwise identical
wording with a different number or an explicit `not`.

A true quote can still be about the wrong subject. "You can use a rate of 14
cents a mile" does not say which driving it covers. Two short model calls check
this. The first sees the quotes and their passages and
names what they cover. The second sees that, the quotes and the question, and
decides whether the question falls within it. They are separate because a model
shown the question and the passages together read "business driving" as driving
for charity. If the question is not covered, the answer is still published, and
`caution` says what the quoted passage covers. The lab shows it above the
answer. It is a warning because the check also doubts some good answers and
misses some wrong ones
([measurements](benchmarks/answer-stage/README.md#wrong-subject-answers)). The
calls add about 3.5 s. The description in the warning is written by the model,
not quoted from the source.

An `ambiguous` reply is shown as the model's clarifying question. When the
question is only "What is the deadline?", the prompt also notes that it does
not say which one. The model still decides from the passages. For yes/no
questions, the local adapter also looks for a passage with opposing wording on
the same terms. It asks which subject the user meant only if it can verify
distinct subject phrases in the two quotes and the user has not already named
one. Clarifications use the insufficient-evidence status, with reason
`clarification_needed`. Reported token usage includes the additional calls.

An empty context, or one with no quotable sentence, bypasses generation.
Malformed replies produce a generation error. The response schema prevents them
when the server supports it, as llama.cpp does.

`faithfulness.citation_coverage` is the fraction of published quotes whose
references all exist. `supported_fraction` measures complete sentence matches
that pass the conflict check. Both are null when there are no quotes.
`flagged_claims` uses one-based positions. The published answer is always under
`answer`; `proposed_reply` is diagnostic and can contain a rejected fact.

These checks measure textual support. The subject check is a model's judgment
and can be wrong. A true quotation can also omit a condition stated elsewhere. Relevance and multi-hop
reasoning still depend on retrieval, the model and source review.
