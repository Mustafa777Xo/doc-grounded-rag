# Sprint 5 evaluation inputs

The starting benchmark is `fictional-benefits-queries.v1`. The 28
source-reviewed questions cover 14 fictional employee-benefits pages. The
same question record supplies the retrieval labels and the reference answer
so both stages can score the same case. The reference comes from the source
review and stays fixed across model runs.

## Canonical records

| Input | Contract and canonical example |
| --- | --- |
| Dataset manifest | The [complete manifest](../tests/fixtures/evaluation/benefits_v1/manifest.json) specifies the dataset and corpus IDs, file names, chunking policy, label provenance, split counts and content hashes. |
| Evidence corpus | Each [chunk record](../tests/fixtures/evaluation/benefits_v1/chunks.jsonl) has a stable chunk ID, document ID, file name, zero-based page and chunk index, half-open character span and text. |
| Questions, relevance labels and reference answers | Each [query record](../tests/fixtures/evaluation/benefits_v1/queries.jsonl) joins the fields illustrated below. Grades are optional. Positive labels require an exact excerpt for every relevant chunk. |
| Run input pin | The [benefits v1 pin](../configs/evaluation/benefits-v1.pin.json) records the versioned dataset ID and the SHA-256 of the canonical manifest. The manifest in turn pins the corpus and all query records, including their order. |

The first development query in JSON Lines form is shown here, formatted for
readability.

```json
{
  "schema_version": "evaluation_query.v1",
  "query_id": "benefits-01",
  "query": "What is the minimum weekly schedule for employee medical eligibility?",
  "category": "exact_term",
  "split": "dev",
  "group_id": "eligibility",
  "answerable": true,
  "relevant_chunk_ids": ["fictional-benefits-v1-p0-s0-e181-7961269ca1df"],
  "graded_relevance": {"fictional-benefits-v1-p0-s0-e181-7961269ca1df": 3},
  "evidence": {"fictional-benefits-v1-p0-s0-e181-7961269ca1df": "at least 30 hours per week"},
  "expected_answer": "At least 30 scheduled hours per week for regular employees."
}
```

An ambiguous question can have relevant evidence for multiple interpretations
and an expected clarification. A no-answer question has empty relevance and
evidence collections and an expected abstention. A provider failure is recorded
as an error. [Label definitions and review history](retrieval-evaluation.md)

## Split and replay policy

Run every question in the selected split once per method in file order. Keep
related questions in the same group and split. Use the 16 development questions
for iteration. The 12 test questions have already been exposed and can be used
for regression checks. A new held-out quality claim needs fresh, source-reviewed
questions fixed before scoring. Changing labels, chunking or split membership
requires a new dataset revision and pin.

Validate the files to print the dataset pin and counts. With the benefits
index built, the second command exercises the development split without loading
a model. Use a new output path for each run.

```sh
uv run --locked --extra dev python -m doc_grounded_rag.eval.dataset --manifest tests/fixtures/evaluation/benefits_v1/manifest.json
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.evaluate_retrieval --manifest tests/fixtures/evaluation/benefits_v1/manifest.json --dataset-pin configs/evaluation/benefits-v1.pin.json --index data/eval/benefits.sqlite --collection benefits-v1 --split dev --mode keyword --output data/eval/s5-dev-keyword.json
```

Every new retrieval comparison records `configuration.dataset_pin` and
`configuration.selected_queries_sha256`. Supplying `--dataset-pin` verifies
the expected revision before opening the index. Omitting the option records
the revision actually loaded. Canonical hashes survive whitespace formatting
and OS line-ending changes. Historical reports retain their original format.

## Run the end-to-end benchmark

Build the benefits index with `python scripts/dev.py lab-index` in the locked
environment. Start the local llama.cpp server and set `GENERATION_PORT` in the
environment or local `.env` to its port. Supply the actual GGUF path loaded
by the server and its build ID. The runner hashes that file and records the
declared runtime alongside the retrieval model revisions and index fingerprint.
[Local model setup](grounded-generation-and-citations.md#run-the-answer-pipeline)

```sh
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.evaluation_pipeline run --manifest tests/fixtures/evaluation/benefits_v1/manifest.json --dataset-pin configs/evaluation/benefits-v1.pin.json --index data/eval/benefits.sqlite --collection benefits-v1 --model-file MODEL.gguf --runtime-version b12857-2f94007cc
```

All four retrieval methods see one verified index snapshot. Every development
question gets one generation evaluation using the hybrid-reranked evidence by
default. Use `--answer-mode` to change that selection, `--split` to select a
different split and `--k` to set the metric cutoff. Generation uses the
configured final passage count. Evaluation requests set temperature 0, seed
42 and disable prompt-cache reuse. The latter can otherwise change the effective
batch and logits. Record the machine and server settings when reproducing a
measurement. [llama.cpp server options](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)

The command prints a unique run directory under `eval/runs/`. Its contents
appear together after computation finishes. Operational failures produce a
nonzero exit and remain visible in the report when query execution was reached.
Configuration and data preflight failures exit before publishing a run.

| Artifact | Inspection |
| --- | --- |
| `config.json` | Run settings, dataset pin, model identity, index hash, package versions and application source hash |
| `retrieval.json` | All four ranked lists, missed labeled chunks at k, per-mode means, population standard deviations across answerable queries and paired dense-baseline deltas |
| `answers.json` | Query IDs, captured model text when returned, proposed claims, packed excerpts, source coordinates, final answers and errors |
| `report.json` and `report.md` | Metrics, expected and observed answers, per-case diagnoses and recurring error patterns |
| `baseline.json` | Compact comparison input, including query hash, method, split, cutoff and metric values |

### Interpreting scores

- **Ranking** uses Precision@k, Recall@k, MRR over the returned list, and
  nDCG@k. Failed answerable queries contribute zero. Population standard
  deviation describes variation across questions. No-answer queries have
  undefined ranking metrics.
- **Reference token F1** uses multiset overlap of Unicode word tokens after
  case folding. **Evidence completeness** is the fraction of labeled excerpts
  present in claim text with a valid citation to that excerpt's chunk, after
  case and whitespace normalization. Scores average over answerable questions.
  An abstention or failure scores zero there. Both proxies are sensitive to
  paraphrases, and token overlap alone can reward an incorrect number or date.
- **Citation coverage** is the fraction of published claims for which every
  reference resolves to the packed passage and the original chunk, file, page
  and character span. **Faithfulness** additionally requires the strict
  sentence-support and conflict check. An off-label citation can be genuine
  and still answer the wrong question. The report counts those separately.
- **Unsupported-claim rates** use published claims and proposed claims as
  separate denominators. Null means the denominator is empty. Identifiable
  claims in rejected structured replies are counted. Free text that cannot
  be parsed remains available as a raw reply with its pipeline error.
- **Abstention** is reported by outcome. A reference with evidence that
  receives an abstention is counted as a false abstention. This convention
  includes ambiguous questions with a clarification reference. Inspect their
  diagnosis before deciding whether an abstention was appropriate. Provider
  failures count as errors. No-answer cases distinguish correct abstention
  from an answer the system should have withheld. One shown with a
  warning counts under `cautioned_false_answers`, not `false_answers`.
- **Ambiguous questions** also have a separate outcome and denominator.
  A fully supported alternatives answer covers every labeled interpretation
  with validated source sentences. For a multi-sentence excerpt, each fragment
  must appear in a supported claim citing that chunk. Partial coverage, zero
  coverage, explicit clarification requests, other abstentions requiring
  review, and pipeline errors are reported
  separately. Review the wording of a clarification against the reference.
  The automatic checks cannot tell whether generic advice asks the right
  follow-up question. The original dataset, split and overall abstention
  metric remain comparable with the Sprint 5 baseline.

### Investigate a failure

Read the question, reference, observed answer and rationale in `report.md`.
Use the corresponding query ID in the raw files to check the first matching rule.

| Primary finding | Evidence to inspect |
| --- | --- |
| `pipeline_error`, `retrieval_error` | Failed stage, recorded error and availability of the local services |
| `retrieval_miss`, `rerank_miss` | Labeled chunks absent from final results. A hybrid hit that disappears after reranking identifies a rerank miss. |
| `chunking_miss` | A labeled chunk was retrieved but its labeled excerpt did not survive packing. Selection and truncation are both possible causes. |
| `citation_miss` | Invalid reference or a published claim without a valid source among the reference labels |
| `generation_miss` | False answer, rejected proposal, failed sentence support, missing labeled excerpt, or malformed model reply |
| `insufficient_evidence_false_negative` | Labeled evidence reached the model and the model abstained |
| `ambiguous` | Reference calls for clarification and the preceding checks did not identify a more specific failure |

The priority list ranks categories by frequency and includes query IDs.
Investigate risk and examples before selecting a fix. These diagnoses are
rule-based explanations; source review can establish a different cause.

## Compare experiments and gate regressions

Replace RUN_ID with the directory printed by the runner.

```sh
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.evaluation_pipeline compare --baseline configs/evaluation/benefits-qwen-dev-quality.baseline.json --candidate eval/runs/RUN_ID/baseline.json
```

The comparison requires the same dataset pin, ordered queries, split, answer
method, cutoff and use of injected components. It exits 1 on incompatible
inputs or a regression. For a fixed replay, the measured baseline supplies
minimum recall, MRR, nDCG, citation coverage, faithfulness and evidence
completeness. Error, false-answer and false-abstention counts may not rise.
Newer baselines also gate increases in off-label claims and ordinary
false abstentions.
A defined baseline rate becoming undefined fails. Numerical tolerance is
1e-9; wall-clock latency has no gate. Small-sample mean changes are review
triggers, without a claim of statistical significance.

The existing cross-platform CI Python check runs the full keyword retrieval,
packing, strict validation and scoring path against a separate measured
first-sentence test-provider baseline. The live Qwen baseline is a local
promotion check for model or generation changes. Keep the live and CI
baselines distinct.

For an intentional tradeoff, retain the original baseline and failing run.
Record the following in the PR and propose the replacement baseline as a
reviewed file change. A reviewed replacement becomes the new comparison input.

| Experiment log field | Record |
| --- | --- |
| Hypothesis and change | Which stage and failure group should improve, and what changed |
| Evidence | Both run IDs, dataset pin, split, model identities and settings |
| Result | Metric deltas, newly failed queries, recoveries and remaining risks |
| Decision | Adopt, revise or reject; rationale, reviewer and follow-up |
