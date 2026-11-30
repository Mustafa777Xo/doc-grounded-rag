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
uv run --locked --extra dev python -m rag.eval.dataset --manifest tests/fixtures/evaluation/benefits_v1/manifest.json
uv run --locked --extra dev python -m rag.pipeline.evaluate_retrieval --manifest tests/fixtures/evaluation/benefits_v1/manifest.json --dataset-pin configs/evaluation/benefits-v1.pin.json --index data/eval/benefits.sqlite --collection benefits-v1 --split dev --mode keyword --output data/eval/s5-dev-keyword.json
```

Every new retrieval comparison records `configuration.dataset_pin` and
`configuration.selected_queries_sha256`. Supplying `--dataset-pin` verifies
the expected revision before opening the index. Omitting the option records
the revision actually loaded. Canonical hashes survive whitespace formatting
and OS line-ending changes. Historical reports retain their original format.
