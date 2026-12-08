# Retrieval and Reranking

Sprint 3 passes one typed query and one candidate shape through dense retrieval,
keyword retrieval, fusion, reranking, evaluation, and grounded generation.

## Query an Existing Index

[Issue #40](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/40) provides a
single-query CLI that normalizes input, reads the existing SQLite collection,
performs dense and BM25 retrieval, fuses candidates, and reranks evidence.
Use an index built with the configured semantic embedding model and revision:

```sh
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.retrieve_rerank_pipeline --query "Who is eligible for benefits?" --index data/index/vector_store.sqlite --collection default
```

The same command works in PowerShell, bash, and zsh. The existing POSIX make
workflow also offers:

```sh
make query QUERY='Who is eligible for benefits?' INDEX=data/index/vector_store.sqlite COLLECTION=default
```

Use `--help` to list options. Flags override the matching environment settings;
the usual candidate-budget validation still applies.

| Flag | Purpose |
| --- | --- |
| `--query` | Required question; quote it as one argument |
| `--query-id` | Optional correlation ID; generated when omitted |
| `--index`, `--collection` | Existing SQLite file and collection |
| `--doc-id`, `--source-file`, `--page` | Repeatable metadata filters; pages are zero-based |
| `--dense-top-k`, `--keyword-top-k` | Per-channel candidate budgets |
| `--rrf-k`, `--rerank-candidates`, `--limit` | RRF constant, fused budget, and final count |
| `--strict-rerank` | Turn an unavailable reranker into an error |

For example, restrict evidence to one source file and page:

```sh
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.retrieve_rerank_pipeline --query "What is the claims deadline?" --source-file policy.pdf --page 2 --limit 3
```

Stdout contains exactly one JSON response. Structured stage logs go to stderr
and contain the query ID, duration, and output/candidate counts. Successful
responses use `retrieval_result.v1` with `succeeded=true`, the normalized typed
`query`, index/model identity, and `candidates` using `retrieval_candidate.v4`.
`status` is `ok`, `fallback` when the reranker was unavailable, or `empty` when
no candidates match. Empty results exit successfully with `candidates=[]` and
do not load models. Candidate timing values and generated query IDs vary across
runs; the schema and canonical key ordering are stable.

Failures exit with code 1 and return `succeeded=false`, `query_id`, and an
`error` containing `stage` and `message`. Stages are `configuration`,
`normalization`, `index`, `dense`, `keyword`, `fusion`, and `reranking`. Argument
syntax errors use argparse's standard stderr help and exit code 2.

`RetrievalService` lives in `doc_grounded_rag.pipeline.retrieval_service` so stage ordering,
logging, and errors remain in the orchestration layer. Python callers receive
a `RetrievalResult` whose `query` and `candidates` can be passed directly to the
generation interface. This command returns evidence; answer generation belongs
to Sprint 4.

The service opens SQLite read-only and reads the schema and all collection rows
in one transaction. Dense scoring and the BM25 corpus then share that immutable
snapshot, including during concurrent index updates. Every call reads a fresh
snapshot. This uses memory proportional to the collection, consistent with the
current small local corpus scope. Missing/unbootstrapped indexes fail; querying
never creates an index. Model name, revision, dimension, and row schemas must
match before inference. Reindex old hash-based collections using the configured
semantic model; a matching vector dimension alone is insufficient.

Prefetch pinned models using the setup command below. A missing dense model is
a `dense` error; reranker availability follows the explicit fallback policy.
For a model-free plumbing check, `python scripts/dev.py smoke` explicitly
injects the hash embedder and no-op reranker, then queries its sample index.
The production CLI has no automatic switch to these test doubles.

## Query Contract

`RetrievalQuery` preserves both the user's input and the deterministic text used
for retrieval. `query_id` connects results and evaluation records across stages.
Filters are immutable sets of document IDs, source filenames, and zero-based
page numbers. An empty set means that dimension is unrestricted.

Query normalization applies NFKC Unicode normalization, Unicode `casefold()`, a
second NFKC pass, and Unicode whitespace trimming and collapse. Punctuation is
preserved. Query expansion and stopword removal remain disabled. Empty results
after normalization are rejected with a `normalization`-stage retrieval error,
while the original text remains available for display and diagnostics.

```json
{
  "schema_version": "retrieval_query.v1",
  "query_id": "query-001",
  "original_text": "  Who is eligible? ",
  "normalized_text": "who is eligible?",
  "filters": {
    "doc_ids": ["benefits-handbook"],
    "pages": [],
    "source_files": ["benefits.pdf"]
  }
}
```

## Candidate Contract

`RetrievalCandidate` always contains the complete `Chunk`. Its `sources` identify
which retrievers found the chunk, while `scores` retain every available stage
score without treating scores from different systems as interchangeable.

- `dense_score` is vector similarity from dense retrieval.
- `keyword_score` is the raw lexical score from keyword retrieval.
- `fusion_score` is the score assigned during candidate fusion.
- `rerank_score` is the cross-encoder score.
- `rank` is one-based when assigned and `null` before ranking.
- `keyword_diagnostics.source_rank` preserves the original BM25 rank after later
  fusion or reranking changes the generic rank.
- `keyword_diagnostics.matched_terms` contains sorted unique normalized terms
  shared by the query and chunk.
- `fusion_diagnostics` records the RRF constant and each contributing channel's
  one-based rank; an absent channel has a null rank. These ranks survive later
  reranking independently of the generic `rank`.

Candidate serialization is now `retrieval_candidate.v4`, adding nullable
`rerank_diagnostics` to v3 (which added `fusion_diagnostics` to v2). Consumers
validating an exact key set must accept these fields. Chunk and vector-index
schemas are unchanged; this output
change does not require reindexing.

All present scores must be finite. A candidate must have a dense or keyword
score, and each retriever score must agree with its corresponding source.

## Dense Retrieval

Dense retrieval embeds only `normalized_text` and records cosine similarity as
`dense_score`. The requested `limit` is the dense top-k budget. Results sort by
descending score and then ascending `chunk_id`, making equal-score order stable.

Metadata filters are applied before scoring and top-k selection. Values within
one dimension are ORed, while populated dimensions are ANDed. For example, two
document IDs and one page match either document only on that page. Empty filter
sets impose no restriction.

A bootstrapped empty collection and a filter with no matching rows both return
an empty candidate tuple. A missing or unbootstrapped collection remains an
actionable `dense`-stage error. Dense retrieval does not apply a score threshold;
a non-empty eligible collection returns its nearest neighbors up to top-k.

## Keyword Retrieval

`BM25KeywordRetriever` builds an immutable in-memory BM25S index from a complete
`Chunk` snapshot sorted by `chunk_id`. Corpus and query text use the same NFKC,
Unicode casefold, and whitespace policy. The explicit token pattern is
`(?u)\b\w+\b`, which retains one-character terms and acronyms while splitting on
punctuation and hyphens. Stemming and stopword removal are disabled.

The retriever uses BM25S 0.3.10 with Lucene scoring, `k1=1.5`, `b=0.75`, float32
scores, and the NumPy backend. It scores against global corpus statistics, then
applies the same metadata filter semantics as dense retrieval before top-k
selection. Positive finite raw scores are stored as `keyword_score`. Ties break
by `chunk_id`.

Tokenless, out-of-vocabulary, zero-score, and unmatched-filter queries return an
empty tuple. The retriever never pads results with zero-score documents.

The lexical index is not persisted. Recreate the retriever from the complete
authoritative chunk snapshot after any addition, text or metadata change,
deletion, BM25S upgrade, or lexical policy change. Because construction always
rebuilds from that snapshot and there is no incremental mutation API, removed or
changed chunks cannot survive in a newly published retriever.

## RRF Fusion and Candidate Assembly

`RRFFusion` implements [issue #38 (S3-07)](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/38).
It uses Reciprocal Rank Fusion: each channel containing a chunk contributes
`1 / (rrf_k + channel_rank)`, and the contributions are summed. An absent channel
contributes zero. Raw cosine and BM25 scores remain separate in `scores`.
See the [original RRF paper](https://cormack.uwaterloo.ca/cormack/cormacksigir09-rrf.pdf)
for the ranking formula; retrieval quality on this corpus still requires the
planned labeled evaluation.

Pass the complete top-k outputs of both retrievers for the same query, filters,
and chunk snapshot. Fusion reconstructs each channel's ranks by descending raw
score, breaking ties by ascending `chunk_id`. This matches both current
retrievers and makes the result independent of input sequence order. The input
generic `rank` is ignored; BM25 `source_rank` must match this canonical order.
Do not remove interior keyword hits before fusion, which would invalidate their
recorded ranks. Apply metadata filters inside the retrievers.

Exact duplicates within a channel contribute once. A chunk found by both
channels appears once with both original scores, source labels, complete chunk
metadata, and lexical diagnostics. Conflicting duplicates or conflicting chunk
content/metadata across channels raise a query-scoped `fusion` error instead of
selecting whichever input arrives first. Already fused/reranked candidates and
candidates supplied to the wrong channel are also rejected.

Fused results sort by descending RRF score, then ascending `chunk_id`. The
candidate budget is applied only after fusion, and output ranks start at one.
Either channel may be empty; both empty returns an empty tuple. The RRF constant
and output budget must be positive. No models, network access, or additional
dependencies are needed by fusion.

```python
from doc_grounded_rag.retrieve import RRFFusion

# settings is the existing doc_grounded_rag.config.Settings instance; query is normalized.
fused = RRFFusion(rrf_k=settings.fusion_rrf_k).fuse(
    query,
    dense_candidates=dense_reader.retrieve(query, limit=settings.dense_top_k),
    keyword_candidates=keyword_retriever.retrieve(query, limit=settings.keyword_top_k),
    limit=settings.rerank_candidate_count,
)
```

For example, with `rrf_k=60`, a chunk ranked second in both channels scores
`2/62`, ahead of a chunk ranked first in only one channel (`1/61`). Tests cover
this math, all input permutations for a small fixture, duplicate conflicts,
budgeting, and offline composition of SQLite dense retrieval with real BM25S.
The cross-encoder is described below; the query CLI wires all three stages.

## Local Cross-Encoder Reranking

`CrossEncoderReranker` implements [issue #39](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/39)
behind the existing `Reranker` protocol. It lazily loads the pinned CPU model
from ADR 0002 using `local_files_only=True`, `trust_remote_code=False`, and
`use_safetensors=False`. Runtime never downloads weights. No new dependencies
are needed. For the supported inference options, see the
[Sentence Transformers CrossEncoder API](https://sbert.net/docs/package_reference/cross_encoder/model.html).

Every input pair contains `query.normalized_text` and the original chunk text.
All fused candidates are scored in batches before applying the final limit.
Results sort by descending raw cross-encoder logit, with `chunk_id` breaking
ties. Raw logits are relevance scores, not calibrated probabilities. The
existing dense/keyword/fusion scores, lexical diagnostics, channel ranks, and
complete chunk citation metadata remain intact.

```python
from doc_grounded_rag.rerank import CrossEncoderReranker

reranker = CrossEncoderReranker(settings)
results = reranker.rerank(query, fused, limit=settings.final_result_count)
```

`rerank_diagnostics` records model name, revision, status, total call latency,
the configured sequence limit, and the untruncated pair token count including
special tokens. `truncated` compares that count with the sequence limit. The
tokenizer uses longest-first truncation across the query/passage pair, with a
maximum of 512 tokens for the selected model. Only model input is truncated;
the stored evidence text and offsets remain unchanged. Timing includes lazy
loading on the first call and is observational, so result JSON containing
latency is not byte-identical across calls.

By default an unavailable model returns the original fused ordering, limited
to the requested result count. Every returned candidate explicitly has
`status="fallback"`, a reason, unknown token count/truncation (`null`), and no
`rerank_score`. A structured WARNING log records the fallback and query ID.
Set `RERANKER_FALLBACK_ON_UNAVAILABLE=false` to fail instead. Invalid inputs,
non-finite scores, wrong output counts/shapes, and inference failures raise a
query-scoped `RerankingError`; they do not silently trigger fallback. Partial
scores are discarded if availability is lost between batches.

Inputs must contain unique, fused, not-yet-reranked candidates. Empty input
returns an empty tuple without loading a model. INFO logs record the model,
latency, candidate/result counts, completed batches, and truncation count.

### Verification and Model Setup

The default suite uses fake scorers and never downloads weights:

```sh
uv run --locked --extra dev python -m pytest tests/test_reranker.py -q
```

Prefetch the ADR's model artifacts once when network access is available:

```sh
uv run --locked --extra dev python scripts/benchmark_retrieval_stack.py prefetch
```

Then run the marked integration test using cached weights. It enables offline
mode and disables fallback so missing models fail rather than count as success.

```sh
# bash/zsh
RUN_LOCAL_MODEL_TESTS=1 uv run --locked --extra dev python -m pytest tests/integration/test_local_reranker.py -q
```

```powershell
$env:RUN_LOCAL_MODEL_TESTS = "1"
uv run --locked --extra dev python -m pytest tests/integration/test_local_reranker.py -q
Remove-Item Env:RUN_LOCAL_MODEL_TESTS
```

The test checks a relevant passage outranks unrelated text and that repeated
calls and different batch sizes preserve ranking. This is a smoke check, not
the labeled quality evaluation planned in issues #41-43.

### Dense-Only Candidate

```json
{
  "schema_version": "retrieval_candidate.v4",
  "chunk": {
    "chunk_id": "benefits-p0-c0",
    "doc_id": "benefits-handbook",
    "source_file": "benefits.pdf",
    "page": 0,
    "chunk_index": 0,
    "char_start": 0,
    "char_end": 48,
    "text": "Eligibility applies to full-time employees only."
  },
  "scores": {
    "dense_score": 0.82,
    "keyword_score": null,
    "fusion_score": null,
    "rerank_score": null
  },
  "sources": ["dense"],
  "keyword_diagnostics": null,
  "fusion_diagnostics": null,
  "rerank_diagnostics": null,
  "rank": null
}
```

### Fused Candidate

```json
{
  "schema_version": "retrieval_candidate.v4",
  "chunk": {
    "chunk_id": "benefits-p0-c0",
    "doc_id": "benefits-handbook",
    "source_file": "benefits.pdf",
    "page": 0,
    "chunk_index": 0,
    "char_start": 0,
    "char_end": 48,
    "text": "Eligibility applies to full-time employees only."
  },
  "scores": {
    "dense_score": 0.82,
    "keyword_score": 3.41,
    "fusion_score": 0.03278688524590164,
    "rerank_score": null
  },
  "sources": ["dense", "keyword"],
  "keyword_diagnostics": {
    "source_rank": 1,
    "matched_terms": ["eligibility"]
  },
  "fusion_diagnostics": {
    "rrf_k": 60,
    "dense_rank": 1,
    "keyword_rank": 1
  },
  "rerank_diagnostics": null,
  "rank": 1
}
```

### Reranked Candidate

```json
{
  "schema_version": "retrieval_candidate.v4",
  "chunk": {
    "chunk_id": "benefits-p0-c0",
    "doc_id": "benefits-handbook",
    "source_file": "benefits.pdf",
    "page": 0,
    "chunk_index": 0,
    "char_start": 0,
    "char_end": 48,
    "text": "Eligibility applies to full-time employees only."
  },
  "scores": {
    "dense_score": 0.82,
    "keyword_score": 3.41,
    "fusion_score": 0.03278688524590164,
    "rerank_score": 7.18
  },
  "sources": ["dense", "keyword"],
  "keyword_diagnostics": {
    "source_rank": 1,
    "matched_terms": ["eligibility"]
  },
  "fusion_diagnostics": {
    "rrf_k": 60,
    "dense_rank": 1,
    "keyword_rank": 1
  },
  "rerank_diagnostics": {
    "model_name": "cross-encoder/ms-marco-MiniLM-L6-v2",
    "model_revision": "c5ee24cb16019beea0893ab7796b1df96625c6b8",
    "max_sequence_length": 512,
    "duration_ms": 12.5,
    "status": "scored",
    "input_tokens": 20,
    "truncated": false,
    "fallback_reason": null
  },
  "rank": 1
}
```

## Deterministic Serialization

`to_json()` sorts object keys, uses compact separators, rejects non-finite JSON
numbers, and sorts filter and source sets. Equivalent contracts therefore emit
the same bytes regardless of set iteration order.

## Retrieval Configuration

The balanced CPU defaults are centralized in `doc_grounded_rag.config.Settings` and can be
overridden with environment variables.

| Environment variable | Default | Purpose |
| --- | ---: | --- |
| `DENSE_TOP_K` | `20` | Dense candidates requested before fusion |
| `KEYWORD_TOP_K` | `20` | Keyword candidates requested before fusion |
| `FUSION_RRF_K` | `60` | Reciprocal Rank Fusion ranking constant |
| `RERANK_CANDIDATE_COUNT` | `20` | Fused candidates sent to the reranker |
| `FINAL_RESULT_COUNT` | `5` | Reranked candidates returned downstream |
| `RERANKER_BATCH_SIZE` | `16` | Query-passage pairs scored per model batch |
| `RERANKER_MAX_SEQUENCE_LENGTH` | `512` | Pair token limit, including special tokens (3-512) |
| `RERANKER_FALLBACK_ON_UNAVAILABLE` | `true` | Return visibly marked fused results when the model cannot load |
| `RERANKER_MODEL_REVISION` | `c5ee24cb16019beea0893ab7796b1df96625c6b8` | Pinned cross-encoder revision |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Dense model repository |
| `RERANKER_MODEL` | `cross-encoder/ms-marco-MiniLM-L6-v2` | Cross-encoder repository |

Startup validation requires positive values, `FINAL_RESULT_COUNT` no greater
than `RERANK_CANDIDATE_COUNT`, and the rerank count no greater than the combined
dense and keyword candidate budgets.

## Stage-Aware Errors

Retrieval failures preserve the typed query ID and one internal stage:
`normalization`, `dense`, `keyword`, or `fusion`. Reranking failures use the
`reranking` stage. These domain errors retain actionable hints and remain the
cause when an outer pipeline boundary adds correlation context.
