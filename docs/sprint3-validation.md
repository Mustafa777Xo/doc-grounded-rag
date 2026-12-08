# Sprint 3 validation and sign-off

Sprint 3 is complete. The selected FMLA profile passed the four #43 gates on ten fresh, agent-reviewed questions. On eight answerable questions, reranking improved MRR from 0.792 to 0.875 and nDCG@5 from 0.819 to 0.878. Fused candidate recall matched dense at 1.000. All 40 query/mode combinations succeeded, with reranked p95 of 235.1 ms against the Windows reference host's 400 ms budget. [Profile, labels, per-query results and reproduction](benchmarks/s3-reference-host/agreement.md)

The owner accepted the agent's live lab check on development question 15 for Sprint 3 and waived a separate human assessment. The agent verified that all four modes returned the labeled schedule/location passage first. The check used the selected FMLA profile. It is recorded as agent-run. Sprint 4 takes the typed retrieval results into grounded generation and citation assembly.

## Earlier validation checkpoints

The real embedding and cross-encoder integration tests passed on Windows x86_64,
Python 3.12.13, on 2026-10-13, with both pinned models running offline. Retrieval,
evaluation, and the Sprint 4 evidence handoff are implemented. Sprint 3 quality
sign-off was still open at this checkpoint because the initial development winner
slightly regressed on held-out ranking.

The final local gate passed with 454 tests, two opt-in skips, and 93.03% coverage;
Ruff, formatting, strict mypy, noop, and smoke passed. Both skipped model tests
were separately opted in and passed. The real-PDF commands below were also run
successfully, including zero writes on reindexing and the expected claims result.
These local results are from Windows. GitHub Actions subsequently passed all
three jobs (Ubuntu, macOS, Windows) for implementation commit `9df10cb` in
[run 38401339818](https://github.com/Mustafa777Xo/doc-grounded-rag/actions/runs/38401339818).
CI runs the default checks, noop, and smoke; it does not run cached real-model
integration tests or establish semantic quality on those other hosts.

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
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.ingest --input tests/fixtures/pdfs/sample_policy.pdf --output data/sprint3/chunks.jsonl --mode overwrite
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.embed_index_pipeline --chunks data/sprint3/chunks.jsonl --index data/sprint3/policy.sqlite --collection policy
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.embed_index_pipeline --chunks data/sprint3/chunks.jsonl --index data/sprint3/policy.sqlite --collection policy
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.retrieve_rerank_pipeline --query "When must claims be filed?" --index data/sprint3/policy.sqlite --collection policy --strict-rerank
```

The second indexing pass must report zero writes. Query stdout is JSON; logs
go to stderr. The sample claims passage is on zero-based page 1.

For dataset evaluation and the fixed tuning experiment:

```sh
uv run --locked --extra dev python -m doc_grounded_rag.eval.dataset --manifest tests/fixtures/evaluation/benefits_v1/manifest.json
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.embed_index_pipeline --chunks tests/fixtures/evaluation/benefits_v1/chunks.jsonl --index data/eval/benefits.sqlite --collection benefits-v1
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
the measurements predate human label review. They describe performance on this fixture.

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

## Earlier quality validation plan for #43

On 2026-10-13 the project owner explicitly chose to keep Sprint 3 open until
quality validation succeeds, rather than carry this criterion into another
sprint. Implementation completion and green CI do not waive the ranking gate.

On 2026-11-29 the project owner confirmed source review. All 28 questions have
an accepted decision in the [review worksheet](benchmarks/s3-label-review.csv)
(16 development, 12 previously evaluated test). The worksheet records the latest
lab decision and UTC timestamp for each query against manifest fingerprint
`edf1bbc2282b680d5d47a7e80e63cc8aaddc87536f6b0a5fe06aff64be485def`.
Reviewer roles appear in the worksheet. Names and free-text notes stay in the
local lab records. The original v1 labels and measured scores remain reproducible.

Review procedure:

1. Read the [complete source corpus](../tests/fixtures/evaluation/benefits_v1/source_pages.json),
   including passages not labeled for a question. Page numbers are zero-based.
   For each worksheet row, check answerability, expected answer, every relevant
   passage, missing relevant passages, and grades. Grade 3 is direct support,
   grade 2 a plausible interpretation of an ambiguous question, and grade 1
   partial support; unlisted chunks receive zero gain in the current evaluator.
2. Set `review_status` to `accepted`, `changes_requested`, or `uncertain`, and
   record reviewer, UTC date, and source-based corrections. Do not accept a label
   because a model retrieved it. For no-answer rows, inspect the entire corpus;
   an empty evidence list alone does not establish missing support.
3. Resolve the scope of ambiguous questions explicitly. In particular, review
   whether "What is the deadline?" includes relative deadlines such as approval
   before a course starts or notice before parental leave, and whether "company
   contribute" includes benefits outside the three labeled monetary policies.
   These are annotation questions, not instructions to relabel model failures.
4. Preserve v1 and its measured results. Apply accepted corrections to a new
   dataset version with recorded provenance and fresh fingerprints. Reviewing
   the old test questions cannot make them held-out again.

The current development set covers eight query groups and the old test set eight
different groups. Explicit negative-answer questions occur in the test set;
development therefore provides weak evidence about that behavior. Fourteen short
synthetic pages also do not represent a real PDF corpus or long-passage truncation.
These limitations require new representative evidence, not a lower quality bar.

The next experiment is fixed as follows before new held-out scores are available:

- Keep the pinned models, chunking policy, and existing eight-row budget/RRF
  grid in `scripts/tune_retrieval.py`. The hypothesis is that the grid can select
  budgets that preserve evidence and improve ranking on reviewed representative
  questions. A successful outcome is not assumed. Any later model or algorithm
  change requires a separate development experiment and recorded rationale.
- Obtain reviewed development examples spanning numeric eligibility, negative
  answers, synonyms, exact terms, acronyms, ambiguity, and missing evidence.
  A domain reviewer should also supply and freeze fresh held-out questions
  without consulting system rankings. Group paraphrases and closely related
  questions together; record the split, corpus, labels, and fingerprints before
  scoring. V1 test queries are diagnostic material only, never fresh holdout.
- Compare all four modes on the same corpus. Choose only from development
  results with the existing recall-first rule, commit the selected configuration
  and dataset fingerprints, then run fresh held-out evaluation once. Persist
  failed and no-answer cases as well as successful queries. Report per-query
  paired changes and sample counts alongside aggregate metrics.
- Require hybrid candidate recall at least as high as the best single channel,
  a strict held-out MRR or nDCG gain from reranking, no query failures, and latency
  within the documented budget. Preserve the development baseline nonregression
  checks. On this host use the recorded 400 ms p95 budget; on another host record
  the original-default development baseline and budget before scoring candidates.
  Do not repeatedly sample test results or enlarge the budget after a failure.
- If the fresh gate fails, retain defaults and keep #43 open. If it passes, review
  the evidence and known regressions before promoting settings, rerun development
  checks and real-model integration tests, then close #43 and Sprint 3.

The next corpus is the [U.S. Department of Labor employee guide to the FMLA](https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/employeeguide.pdf)
(WH1506, March 2022). The local PDF is `data/pdfs/fmla-employee-guide.pdf`,
SHA-256 `911c8c2635a739e2255daf91fda3f703272b6e20352e39d4153be1a360f1463e`.
It has 20 PDF pages, including flowcharts and numbered booklet pages. The
current ingestion run produced 38 chunks. Use PDF viewer page numbers for
manual review and subtract one for retrieval's zero-based page field.
On 2026-11-29 the reviewer accepted FMLA development questions 01 and 04 and
requested changes on 02, 03, 05, 06 and 07. The review identified unreadable
flowchart text and a word clipped by chunk overlap. The saved results also put
passages about medical opinions above the passages explaining who pays.

A separate development experiment tested shorter sentence-aligned passages to
reduce mixed topics within each embedding, then a configurable payment paraphrase
to align cross-encoder input with cost terminology. It kept the same PDF,
models, budgets and questions, and mapped each proposed evidence excerpt to its
new passage on the same page. No test questions were used. The three rows below
describe the hybrid + reranker result at five on six answerable development
questions. The seventh question has no reference evidence.

| Corpus and scoring input | MRR | Recall@5 | nDCG@5 | Ranks of payment evidence (#06) |
| --- | ---: | ---: | ---: | --- |
| Original 38 passages | 0.8889 | 1.0000 | 0.9017 | 3, 4 |
| 82 sentence-aligned passages | 0.9167 | 0.9167 | 0.8524 | 2, other absent |
| Same 82 passages with payment paraphrase | 1.0000 | 1.0000 | 0.9412 | 1, 3 |

The shorter passages also lowered standalone keyword MRR from 0.7778 to
0.5833 and hybrid MRR from 0.9167 to 0.6250. The payment paraphrase only
affects the cross-encoder. All 28 method/question combinations completed.
This diagnostic replay used proposed labels on exposed development questions.
The revised passages subsequently received seven source checks recorded under
Codex in the lab. The subsequent FAQ-derived test passed ranking, latency and
failure gates. Hybrid candidate recall fell below dense retrieval, keeping #43
open. [Test results](benchmarks/fmla-faq-validation/README.md) ·
[Lab reproduction instructions](lab.md#replay-the-five-reported-problems)

The follow-up FMLA profile retains all dense and keyword hits by raising the
rerank budget from 10 to 15. All ten fresh test queries preserved their complete
candidate union. Reranked p95 exceeded 400 ms, leaving #43 open.
[Fusion validation and lab command](benchmarks/fmla-union-validation/README.md)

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
