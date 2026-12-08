# Retrieval evaluation

Issue #41 adds a versioned dataset and validator. Issue #42 adds ranking metrics
and a comparison runner using the production retrieval stages. Tests with hash
embeddings and fake scorers verify behavior, not semantic model quality.

## Corpus and label provenance

`tests/fixtures/evaluation/benefits_v1/` contains 14 fictional employee-benefits
pages and 28 questions. The pages represent extracted text, with simulated
`fictional-benefits.pdf` provenance and zero-based page numbers. There is no
corresponding PDF: this fixture exercises chunking and retrieval data contracts,
not PDF parsing. It is not actual company policy.

The questions and evidence labels were authored by the assistant from the source
pages without consulting retrieval output. The project owner subsequently confirmed
source review of all 28 questions. See the [review worksheet](benchmarks/s3-label-review.csv). Each positive
label includes an exact source excerpt and a short expected answer or clarification.
The corpus includes an unqueried remote-work policy as a distractor.

| Artifact | Purpose |
| --- | --- |
| `source_pages.json` | Authored page text and corpus identity |
| `questions.json` | Authored queries, page/excerpt labels, grades, and split assignments |
| `chunks.jsonl` | Derived `chunk.v1` records with stable production chunk IDs |
| `queries.jsonl` | Derived `evaluation_query.v1` records referencing those IDs |
| `manifest.json` | Dataset/corpus versions, chunking policy, hashes, and split counts |

Production `ChunkSplitter` and `ChunkIdGenerator` produce the chunks using
target size 512, overlap 64, and hard maximum 768 characters. These short pages
produce one chunk each. Longer-document and cross-chunk behavior need additional
fixtures before drawing broad quality conclusions.

## Query schema

Each UTF-8 JSONL line is one object. Blank lines, duplicate JSON keys, unknown
fields, missing required fields, and coerced field types are rejected.
`EvaluationQuery` in `src/doc_grounded_rag/eval/dataset.py` defines the schema; its
`model_json_schema()` method exposes a machine-readable JSON Schema.

| Field | Meaning |
| --- | --- |
| `schema_version` | Exactly `evaluation_query.v1` |
| `query_id`, `query` | Unique nonblank ID and query text |
| `category` | `semantic`, `exact_term`, `acronym`, `ambiguous`, or `no_answer` |
| `split` | `dev` or `test` |
| `group_id` | Related questions that must stay in the same split |
| `answerable` | Whether the corpus provides relevant evidence |
| `relevant_chunk_ids` | Unique stable chunk IDs; empty for no-answer queries |
| `graded_relevance` | Optional ID-to-integer map covering exactly the relevant IDs |
| `evidence` | Exact nonblank excerpt for each relevant chunk ID |
| `expected_answer` | Source-based answer, clarification, or abstention expectation |

Grades are 1 (useful supporting evidence), 2 (relevant partial evidence or an
alternative interpretation), and 3 (direct answer evidence). Unlisted chunks are
unjudged/nonrelevant for this fixture and have implicit grade 0. This first set
uses grades 2 and 3. When grades are omitted, metrics use binary
relevance. The validator checks structure and exact excerpts; it cannot prove
that a human would agree with a relevance judgment or expected answer.

Three ambiguous questions cover deadlines, leave carryover, and employer
contributions. They have positive evidence for the plausible interpretations and
expect clarification. Here `answerable=true` means evidence exists; it does not
mean the query has one unambiguous answer. Three no-answer questions concern an
unstated dental spending cap, gym discounts, and pet coverage. Their category is
`no_answer`, `answerable=false`, IDs are empty, and evidence/grade maps are empty.
These cases must be reported separately from answerable-query ranking metrics;
provider errors must never count as successful abstentions.

## Splits and integrity

There are 16 development and 12 held-out test questions. Related questions share
`group_id`; no group may span both splits. Normalized duplicate queries are
rejected across the entire dataset. Tune only on development questions and report
test results separately. The shared corpus is intentional for retrieval; the
group check prevents declared query-group leakage, not all possible semantic
overlap. Human review should check related questions before extending the set.

The manifest pins logical SHA-256 fingerprints of the typed chunk and query
records. Changing content, provenance, labels, or record order invalidates the
fingerprint; changing indentation or LF/CRLF line endings does not. Chunk IDs
are also recomputed from their document, page, offsets, and text. Unknown IDs,
stale IDs, duplicate IDs, missing evidence, and incorrect split counts fail
validation. Manifest file paths must stay inside the dataset directory.

## Validate and reproduce

Run from the repository root using the pinned environment:

```sh
uv run --locked --extra dev python -m doc_grounded_rag.eval.dataset --manifest tests/fixtures/evaluation/benefits_v1/manifest.json
uv run --locked --extra dev python scripts/build_eval_fixture.py --output-dir data/eval/benefits-rebuilt
uv run --locked --extra dev python -m doc_grounded_rag.eval.dataset --manifest tests/fixtures/evaluation/benefits_v1/manifest.json --chunks data/eval/benefits-rebuilt/chunks.jsonl
```

Validation prints one JSON result and exits nonzero on failure. `--chunks`
validates against an alternative current chunk artifact, including the corpus
fingerprint; it does not silently accept a different corpus. The builder resolves
its default source directory relative to its own file, so the checkout can move
between directories and operating systems. A regression test rebuilds from a
different working directory with spaces and compares all derived records.

To index this fixture for future model comparisons, with the pinned embedding
weights already cached:

```sh
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.embed_index_pipeline --chunks tests/fixtures/evaluation/benefits_v1/chunks.jsonl --index data/eval/benefits.sqlite --collection benefits-v1
```

This indexing command requires the real model; dataset validation and rebuilding
do not. The [Sprint 3 measurements](sprint3-validation.md) record the first real-model
development and held-out comparisons, including a failed held-out reranking gate.

Edit authored source pages and questions before regenerating derived files.
Review label and split changes together, update dataset/corpus versions for
meaningful revisions, and retain the old version for comparable experiments.
Never replace gold labels with the retriever's output. The initial fixture is
small and synthetic. Add representative reviewed domain data
before using it to select production quality thresholds.

## Compare retrieval modes

After building the fixture index above and caching the selected models, run:

```sh
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.evaluate_retrieval --manifest tests/fixtures/evaluation/benefits_v1/manifest.json --index data/eval/benefits.sqlite --collection benefits-v1 --split dev --k 5 --output data/eval/benefits-dev-v1.json
```

The default mode order is `dense`, `keyword`, `hybrid`, `hybrid_rerank`.
Repeat `--mode` to select a subset. Keyword-only runs require an existing index
with the exact fixture chunks, but load neither embedding nor reranker models.
The default split is `dev`. Use `--split test` and a new report path for held-out
evaluation once choices are fixed; the runner never combines both splits.

One read-only index snapshot supplies all queries and modes. Preflight rejects
missing/extra chunks or differences in text, page, offsets, and other provenance.
An index update during the run cannot change that snapshot. Dense modes verify
model name, revision, and dimensions; keyword-only mode ignores vector identity.
The ordinary query CLI retains its existing hybrid-plus-rerank behavior.

All modes share `--limit` (default `FINAL_RESULT_COUNT`, normally 5). `--k` must
be positive and no larger than this output limit. `--dense-top-k`,
`--keyword-top-k`, `--rrf-k`, and `--rerank-candidates` override the corresponding
settings. Dense/keyword modes return their channel ranking directly. Hybrid
modes fuse the same channel budgets with RRF; only `hybrid_rerank` applies the
cross-encoder. Hybrid candidate limits and final output limits remain explicit.

The evaluation runner forces strict reranking regardless of the application's
fallback setting. Missing weights or scoring errors create failed query records;
they do not substitute hybrid output and call it reranked. Processing continues
through the remaining queries and modes. The JSON report is saved even if some
queries fail, and the CLI exits 1. Preflight errors produce a JSON error and no
report. Successful runs exit 0. Stdout contains a single JSON summary, and stage
logs go to stderr. Existing report files are never overwritten.

## Metric conventions (`retrieval_metrics.v1`)

| Metric | Definition |
| --- | --- |
| Precision@k | Relevant hits in the first k positions divided by k, even with fewer returned hits |
| Recall@k | Relevant hits in the first k positions divided by the total number of relevant labels |
| Reciprocal rank / MRR | Reciprocal of the first relevant rank in the entire returned list, or zero; MRR is its mean |
| nDCG@k | DCG using gain `2^grade - 1` and discount `log2(rank + 1)`, divided by ideal DCG at k |

MRR is bounded by the recorded output limit, not an unbounded search over the
corpus. Omitted grades use binary gain 1. Unlisted IDs have gain 0. Duplicate
hits are rejected as a failed query instead of receiving repeated credit. Input
order defines rank; the production retrieval stages break score ties by chunk
ID. Zero results with positive labels score zero on every ranking metric.

No-answer queries have `metrics: null` and are excluded from ranking means.
Their empty/nonempty outcomes and failures are counted separately. These are
retrieval outcomes, not generated-answer abstention judgments: dense retrieval
currently returns nearest neighbors even for unsupported questions. Ambiguous
queries use their authored positive evidence labels for ranking evaluation.

Failed answerable queries have null per-query metrics but contribute zero to
aggregate means. This keeps errors from improving the comparison by removing
difficult queries. Each aggregate records its total, answerable, no-answer,
failed, and zero-result counts. With no answerable queries, ranking means are
null. Reports include paired per-query and mean score deltas against dense when
that baseline is selected, using the same failure penalty and query set.

## Reports and reproducibility

`retrieval_comparison.v1` persists the full dataset manifest, effective settings
and their fingerprint, selected split/cutoff/modes, model revisions, index schema
and vector/content fingerprint, Python/platform/package versions, and a hash of
the installed RAG Python sources. The source hash includes uncommitted code and
normalizes line endings. The index fingerprint ignores creation/update times.
Absolute paths in settings can change the configuration fingerprint after a move;
the corpus, labels, index content, and source fingerprints remain portable.

Each query record includes its labels, category, source evidence, raw retrieval
response with candidates and diagnostics, status, error stage/message, metrics,
and elapsed time. `injected_components` identifies Python API runs using custom
providers or rerankers; the CLI always uses the production local models. Keep
these reports under ignored `data/`, especially when evaluating private corpora.

Latency p50/p95/p99 uses linear interpolation at `(n - 1) * quantile` over all
query attempts, including failures. Each mode owns its embedding model instance;
the first query includes loading, subsequent queries reuse it, and BM25 is rebuilt
per query just as in the current retrieval service. Snapshot setup is timed
separately. There is no warmup, and shared process imports/OS caches can affect
mode timings. These are mixed cold/warm execution percentiles, not isolated
steady-state inference measurements. Failed-query timings are not comparable to
successful inference timings; examine the failure counts before interpreting them.

For fixed data, models, settings, and environment, rankings and metric values
should repeat. Timing fields and reranker timing diagnostics naturally vary, and
bitwise equality across different hardware is not guaranteed. The tests verify
repeatable ordering and metrics with explicit deterministic doubles. Model-backed
quality comparisons are recorded in [Sprint 3 validation](sprint3-validation.md).
The development-selected profile remains unpromoted because held-out reranking
slightly regresses. #43 quality sign-off remains open; no model improvement is
inferred from the unit-test results.
