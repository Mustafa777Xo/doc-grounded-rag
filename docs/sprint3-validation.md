# Sprint 3 validation and remaining quality gate

The real embedding and cross-encoder integration tests passed on Windows x86_64,
Python 3.12.13, on 2026-10-13, with both pinned models running offline. Retrieval,
evaluation, and the Sprint 4 evidence handoff are implemented. Sprint 3 quality
sign-off remains open: the development winner slightly regresses on held-out
ranking, so application defaults have not been changed.

The final local gate passed with 454 tests, two opt-in skips, and 93.03% coverage;
Ruff, formatting, strict mypy, noop, and smoke passed. Both skipped model tests
were separately opted in and passed. The real-PDF commands below were also run
successfully, including zero writes on reindexing and the expected claims result.
These are Windows results; configured macOS/Linux CI is not a claim of local
verification on those platforms.

## Reproduce from a fresh checkout

Run from the repository root; these commands work in PowerShell, bash, and zsh.
Use a new evaluation output filename/directory for each experiment.

```sh
uv sync --locked --extra dev
uv run --locked --extra dev python scripts/dev.py setup
uv run --locked --extra dev python scripts/benchmark_retrieval_stack.py prefetch
uv run --locked --extra dev python scripts/dev.py models
uv run --locked --extra dev python scripts/dev.py check
uv run --locked --extra dev python scripts/dev.py noop
uv run --locked --extra dev python scripts/dev.py smoke
```

Prefetch downloads only the pinned model artifacts; inference constructors use
`local_files_only=True`. `models` opts into the marked integration tests and sets
offline flags in its child process. The default check and smoke use explicit
test doubles and require neither model downloads nor inference services. MCP
authentication is not needed by any of these application commands.

To exercise the PDF ingestion/query path with real models:

```sh
uv run --locked --extra dev python -m rag.pipeline.ingest --input tests/fixtures/pdfs/sample_policy.pdf --output data/sprint3/chunks.jsonl --mode overwrite
uv run --locked --extra dev python -m rag.pipeline.embed_index_pipeline --chunks data/sprint3/chunks.jsonl --index data/sprint3/policy.sqlite --collection policy
uv run --locked --extra dev python -m rag.pipeline.embed_index_pipeline --chunks data/sprint3/chunks.jsonl --index data/sprint3/policy.sqlite --collection policy
uv run --locked --extra dev python -m rag.pipeline.retrieve_rerank_pipeline --query "When must claims be filed?" --index data/sprint3/policy.sqlite --collection policy --strict-rerank
```

The second indexing pass must report zero writes. Query stdout is JSON; logs
go to stderr. The sample claims passage is on zero-based page 1.

For dataset evaluation and the fixed tuning experiment:

```sh
uv run --locked --extra dev python -m rag.eval.dataset --manifest tests/fixtures/evaluation/benefits_v1/manifest.json
uv run --locked --extra dev python -m rag.pipeline.embed_index_pipeline --chunks tests/fixtures/evaluation/benefits_v1/chunks.jsonl --index data/eval/benefits.sqlite --collection benefits-v1
uv run --locked --extra dev python scripts/tune_retrieval.py --manifest tests/fixtures/evaluation/benefits_v1/manifest.json --index data/eval/benefits.sqlite --collection benefits-v1 --output-dir data/eval/tuning-run
```

The script compares eight fixed configurations on development queries. It saves
raw final-result and candidate-budget comparisons, freezes `selection.json`,
then evaluates the selected configuration on the held-out split and repeats its
development run. It aborts on failed queries or a changed index. Its exit status
reports experiment execution/repeatability; `quality_promotion_ready` in the
summary separately reports the held-out quality gate. A successful experiment
can correctly conclude that a candidate should not be promoted.

## Measurements and decision

The [recorded summary](benchmarks/s3-tuning-windows-x86_64.json) includes the
grid, model/package revisions, dataset/index/source fingerprints, per-query
ranking changes, aggregate metrics, and latency. Raw reports remain in ignored
`data/eval/sprint3/tuning-v2/` on the measurement machine and can be regenerated.
The corpus is 14 synthetic extracted pages with 28 assistant-authored questions;
human label review remains pending. Results are an engineering benchmark, not
evidence of production accuracy.

The development-selected [candidate profile](../configs/retrieval/benefits-dev-candidate.json)
uses dense=10, keyword=5, RRF constant=60, rerank budget=10, final count=5. It is a
reviewable configuration artifact, not an automatically loaded settings file.
Application defaults remain 20/20/60/20/5.

| Split / mode | Recall@5 | MRR | nDCG@5 |
| --- | ---: | ---: | ---: |
| Dev, original-default reranking | 0.982143 | 1.000000 | 0.987991 |
| Dev, candidate hybrid | 0.982143 | 0.857143 | 0.882329 |
| Dev, candidate reranking | 1.000000 | 1.000000 | 0.998778 |
| Held-out, candidate hybrid | 1.000000 | 0.939394 | 0.949718 |
| Held-out, candidate reranking | 1.000000 | 0.931818 | 0.948243 |

Positive-label denominators are 14 development and 11 held-out queries; the two
development and one held-out no-answer queries are counted separately. No
queries failed. No-answer questions still return neighbors: grounded generation
must determine whether evidence supports an answer, rather than treating a
nonempty retrieval result as proof of answerability.

Candidate recall at the 10-chunk rerank boundary is 1.0 on both splits, matching
the best single retriever. On development, keyword-only recall at its smaller
budget is 0.946429; hybrid retains the evidence from dense retrieval. Reranking
improves development MRR/nDCG, and a repeated run produced identical rankings and
metrics with the real models.

Selection prioritizes recall, then MRR, then nDCG, then smaller rerank/channel
budgets. The exploratory first run incorrectly prioritized nDCG across different
final cutoffs; that rule was corrected before inspecting held-out scores. The
three-result variant's perfect development nDCG hid lost supporting evidence,
so it did not win the corrected selection. Changing RRF from 60 to 20 or 100
offered no final quality gain in this grid. Held-out results never selected or
reselected the configuration.

The local latency budget is 400 ms mixed cold/warm p95 for hybrid-plus-rerank,
derived from the original-default run's observed 262.9 ms p95, rounded up to a
100 ms bucket plus one 100 ms bucket for scheduler noise. Candidate p95 was
192.2 ms on development, 197.3 ms on repeat, and 259.6 ms held-out. Excluding the
first development query gives 174.6 ms p95. This is a host-specific observation,
not a timing assertion for shared CI or other laptops; tiny datasets and cache
effects make latency estimates noisy.

## Regression analysis

- `benefits-13`, “What is the deadline?”: lexical fusion boosts unrelated
  approval/policy passages and lowers nDCG relative to dense retrieval. The
  reranker recovers the labeled enrollment, claims, appeals, and PTO evidence.
- `benefits-04`, `benefits-08`, and `benefits-14`: reranking corrects confusion
  between eligibility/enrollment, claims/appeals, and parental/annual/sick leave.
- Held-out `benefits-17`, the 27-year-old dependent question: the relevant
  under-26 dependent passage moves from rank 3 to rank 4 after reranking. The
  model favors other employee-plan passages; numeric eligibility and negative
  answers need further reviewed examples.
- Held-out `benefits-28`, the ambiguous contribution question: reranking improves
  the ordering of tuition, transit, and retirement evidence, but this gain does
  not offset the dependent-query regression in aggregate MRR or nDCG.

The held-out `reranking_improves` gate is false, while candidate recall, failure,
and latency gates pass. Keep #43 and Sprint 3 quality sign-off open. Do not tune
against these held-out questions or rewrite their labels to match model output.
The next quality iteration needs reviewed, representative development examples,
a predeclared model/ranking experiment, and fresh held-out validation. The
current candidate remains available for review without changing global defaults.

## Sprint 4 handoff

`RetrievalResult.query` and `.candidates` directly satisfy the existing
`Generator.generate(query, context)` interface. Candidates retain source file,
document ID, zero-based page, chunk ID/index, character offsets, full text, scores,
and diagnostics. The PDF-to-index-to-retrieval regression exercises this handoff
with `NoOpGenerator`; it checks wiring and citation provenance, not answer quality.
`status=empty` passes empty context; `fallback` is visibly degraded retrieval;
stage failures are errors, not abstentions. Sprint 4 still owns context packing,
grounded generation, citation checks, and unsupported-question handling.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| Cached model cannot load | Run prefetch online once, then `scripts/dev.py models`; verify the configured revision and cache location |
| Windows symlink privilege error during prefetch | Updated prefetch serializes downloads on Windows to avoid the Hub's initial capability-detection race; normal copy-based caching needs no administrator session |
| Embedding model/revision/dimension mismatch | Build a new collection with the selected embedding model; do not reuse hash embeddings for semantic queries |
| Evaluation corpus mismatch | Index the exact fixture `chunks.jsonl`, with no extra or missing chunks |
| Existing report path | Choose a new output file/directory; reports intentionally refuse overwrite |
| Failed reranker comparison | Read the per-query error; comparisons disable fallback so failures cannot masquerade as quality results |
| Unexpected budgets after updating code | Existing `.env` values override defaults; setup preserves that file, so explicitly review its settings |
