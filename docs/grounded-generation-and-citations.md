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
`system` message contains the grounding instructions and JSON reply format.
Its `user` message encodes the original question and an ordered array of
evidence records. Each record contains the citation ID and the exact packed
excerpt. File names, page numbers and offsets stay in the application's citation
map. When allocating a model window, count the complete messages with the
provider's chat template, including JSON framing and the reserved reply budget.

```python
from doc_grounded_rag.generate import AnswerStyle, build_grounded_prompt

prompt = build_grounded_prompt(result.query, context, style=AnswerStyle.CONCISE)
messages = [
    {"role": "system", "content": prompt.system},
    {"role": "user", "content": prompt.user},
]
```

Concise style asks for short claims. Detailed style asks for supported
conditions and exceptions. Both require a citation for every claim and instruct
the model to abstain when the passages are insufficient or conflict on a
necessary fact.

For the handbook example above, this is a valid model reply:

```json
{"status":"grounded_answer","claims":[{"text":"Submit claims within 30 days.","citation_ids":["c1"]}]}
```

`prompt.validate_reply(raw_json)` validates the reply structure and resolves
reference membership against the packed IDs. An abstention uses
`{"status":"insufficient_evidence","claims":[]}`. The strict guardrail below
checks each proposed claim against the cited text.

## Generate a structured reply

Start a local chat server with an instruction-tuned model that supports system
messages. For example, with llama.cpp installed and a GGUF file already on disk,
replace the path below with your model's path. The alias must match the name
passed to Python. [llama.cpp server guide](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)

```sh
llama-server -m path/to/model.gguf --alias rag-local --host 127.0.0.1 --port 8080
```

Using the prompt built above, request a reply and inspect its status and claims.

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
| Cited answer or explicit abstention | A validated `ModelReply` |
| Timeout on the last attempt | `GenerationTimeout` |
| Unavailable server, rejected request or invalid chat envelope | `ProviderError` |
| Truncated completion, invalid reply JSON or unknown citation | `InvalidModelReply` |

Tests can inject a `CompletionProvider` that returns a fixed reply string.
It goes through the same claim and citation validation as the local server.

## Run the answer pipeline

Install the CPU build of llama.cpp for your OS and download a local
instruction-tuned GGUF. For the Windows assessment we used build `b12857`
and Qwen2.5-1.5B-Instruct Q4_K_M, revision
`91cad51170dc346986eccefdc2dd33a9da36ead9`. Keep these files outside Git.
[llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases)
· [Model files](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/tree/91cad51170dc346986eccefdc2dd33a9da36ead9)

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

For concise answers, the local llama.cpp adapter can make a focused second
attempt when the initial answer is withheld or cites only lower-ranked
passages. It selects a complete sentence from the leading packed passage
using a JSON-schema constraint. A separate call checks whether that quote
answers the specific question. The application resolves its citation and
checks the quote against all packed passages, including possible conflicts.
If the quote fails these checks, the initial answer or abstention stands.
Model-based relevance judgments can still make mistakes.

An abstained short question with an unspecified subject can prompt a follow-up
such as “Which deadline do you mean?” For yes/no questions, the local adapter
also checks for a passage with opposing wording on the same terms. It asks
which subject the user meant only if it can verify distinct subject phrases
in the two quotes and the user has not already named one. Clarifications use
the existing insufficient-evidence status, with reason `clarification_needed`.
Raw evaluation artifacts retain the model replies for each attempt. Reported
token usage includes the additional calls.

Strict mode checks all proposed claims. Every reference must resolve to a
packed segment. Each claim must match one complete sentence in each cited
segment, allowing whitespace normalization. This catches changed quantities,
negation and invented wording. A quote is also withheld when another packed
sentence has otherwise identical wording with a different number or an explicit
`not`. The answer contains the ordered claims and the
used citation objects, including the packed prefix span when truncated.
Malformed replies and unknown references produce a generation error. An empty
context bypasses generation. A model abstention or a failed sentence check
withholds the entire answer and gives a reformulation hint.

`faithfulness.citation_coverage` is the fraction of proposed claims whose
references all exist. `supported_fraction` measures complete sentence matches
that pass the conflict check.
Both are null for zero claims. `flagged_claims` uses one-based claim positions.
The published answer is always under `answer`; diagnostic model proposals can
contain rejected text.

These checks measure textual support. A true quotation can answer the wrong
question, or conflict with another passage. Relevance, conflict resolution and
multi-hop reasoning still depend on retrieval, generation and source review.
Strict matching can also withhold valid paraphrases, list items, unpunctuated
passages and claims clipped by the evidence budget. Sprint 5 covers broader
quality measurement.
