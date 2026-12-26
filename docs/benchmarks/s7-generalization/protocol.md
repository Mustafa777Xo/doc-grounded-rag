# Sprint 7 generalization protocol

Status: reference draft — never approved and not in force. Sprint 7 resumed
on 2026-12-26 under the shorter [working protocol](../../generalization-evaluation.md),
which was written on the macOS host on 2026-12-05 together with its code and
the drafted questions. This draft goes further in six places the working
protocol does not adopt: `numeric_limit` and `negative_answer` categories, an
`evaluation_query.v2` schema, test-only manifests, a separate
`category_report.v1` command, clause coverage for exceptions, and a reviewed
correct/incomplete/incorrect label for every published answer. The owner may
adopt any of them before the question freeze. The text below is unchanged and
keeps the `rag` module names of its time.

This protocol implements S7-01 ([issue #61](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/61)).
It makes the [Sprint 7 measurement rules](../../sprints/SPRINT_7_EXECUTION_BOARD.md#measurement-rules)
precise. It does not relax them. It must be committed before any Sprint 7
question exists. After the question set is frozen (S7-05), any change to this
protocol is recorded with a date and reason and cannot use system output on
the frozen questions.

## 1. Pipeline under test

The pipeline under test is the runtime behavior of `main` at the sprint start:
`f74a469` (`origin/main`, 2026-12-05). `dev` at `a3dd7f6` differs only in the
Sprint 7 board and `AGENTS.md`. The local `main` branch on the Windows checkout
is stale (`5e5f19e`) and is not the reference.

| Component | Setting |
| --- | --- |
| Embedding | `sentence-transformers/all-MiniLM-L6-v2` at `c9745ed1d9f207416be6d2e6f8de32d1f16199bf` ([ADR 0002](../../decisions/0002-local-retrieval-stack.md)) |
| Reranker | `cross-encoder/ms-marco-MiniLM-L6-v2` at `c5ee24cb16019beea0893ab7796b1df96625c6b8`, max sequence length 512 |
| Chunking | Standard CLI policy: target 512, overlap 64, hard maximum 768 characters, `min_size` 0. Not the upload chunking and not the FMLA sentence profiles. |
| Retrieval budgets | Application defaults: dense 20, keyword 20, RRF k 60, rerank candidates 20, final results 5. No profile `.env`, no reranker query aliases, `reranker_preserve_shared_first=false`. |
| Reranking | Strict. The evaluation runner disables fallback; a reranker failure is a failed query, never a hybrid substitute. |
| Answer model | Qwen2.5-1.5B-Instruct Q4_K_M, revision `91cad51170dc346986eccefdc2dd33a9da36ead9`, GGUF SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` ([generation setup](../../grounded-generation-and-citations.md#run-the-answer-pipeline)). Loopback llama.cpp server, 4096-token context, alias `rag-local`. |
| Generation | Concise style, evidence budget 1024 tokens, maximum 512 output tokens, 60 s timeout. Evaluation requests use temperature 0, seed 42 and `cache_prompt=false`. |
| Answer evidence | `hybrid_rerank` final results (the runner's default `--answer-mode`). Metric cutoff k = 5. |

No model, prompt, guardrail, budget or chunking change is made in response to
Sprint 7 results. Evaluation and reporting code may change before the run
(section 7). Upload-only work (S7-09, #59) may merge before the run only if
the CLI chunking regression snapshot is intact.

Runtime paths that must be identical to `f74a469` at the run commit:
`src/rag/config.py`, `chunking/`, `contracts/`, `embed/`, `index/`, `retrieve/`,
`rerank/`, `generate/`, `storage/`, `ingest/`, `pipeline/ingest.py`,
`pipeline/embed_index_pipeline.py`, `pipeline/retrieval_service.py`,
`pipeline/answer_service.py` and `eval/faithfulness_checks.py` (a runtime
guardrail). Any difference is listed with evidence that it does not affect
the CLI path. Otherwise the run does not test the declared pipeline.

Before the run, print the effective `Settings` on the run host without
running any question, and confirm the values above. Local `.env` overrides
apply to the evaluation CLI.

### Run record

The runner writes `config.json` (`quality_config.v1`) with the model alias,
GGUF SHA-256, declared runtime build, retrieval configuration and its
fingerprint, dataset pin, `selected_queries_sha256`, index schema and SHA-256,
Python, platform, package versions and `rag_source_sha256`. It does not record
the following, so the results page records them by hand:

- run commit, `git status` (clean) and `git diff --stat f74a469..<run commit> -- src/rag`
- host model, CPU, memory and OS version
- llama.cpp build string and the full `llama-server` command line
- the `scripts/dev.py health` output immediately before the run
- the S7-06 benefits development replay run ID on the same host, as host context
- every run ID, including runs ended by an operational failure

## 2. Question categories and labels

Questions are drafted from the source text only (S7-04), reviewed by the owner
and frozen with a committed dataset pin (S7-05) before any retrieval or
generation. The whole set is held out.

| Reporting category | Definition | Label in the dataset |
| --- | --- | --- |
| Ordinary answerable | One rule or fact answers the question | `answerable=true`, positive labels, category is one of the sub-types below |
| Multi-clause exception | The correct answer needs a rule and its exception, condition or limit; omitting a clause makes the answer wrong or misleading | `answerable=true`, new category `exception` (extension E1) |
| Ambiguous, needs clarification | Two or more source rules fit the wording and give different answers | `category=ambiguous`, `answerable=true`, one labeled chunk and excerpt per interpretation, `expected_answer` states the clarification |
| Unanswerable | The document does not contain the answer, after a whole-document check | `category=no_answer`, `answerable=false`, empty labels and evidence, `expected_answer` states the abstention |

Ordinary sub-types:

| Sub-type | Existing value | Note |
| --- | --- | --- |
| Exact term | `exact_term` | Uses the document's wording |
| Paraphrase | `semantic` | Same meaning, different wording |
| Definition or acronym | `acronym` | Used for both, as in the benefits set |
| Numeric limit | new `numeric_limit` (E1) | Amounts, durations, counts, thresholds |
| Negative answer | new `negative_answer` (E1) | The document states that something is not allowed, covered or required. It is answerable and distinct from `no_answer`. |

Each question has one primary category. A question that is both an exception
and a numeric limit is labeled `exception`. Paraphrases of the same rule share
a `group_id`. All questions use `split=test` (extension E2).

Label rules, consistent with `evaluation_query.v1` validation
(`src/rag/eval/dataset.py:36-69`):

- Every labeled chunk has one exact, contiguous source excerpt.
- Grades: 3 direct answer evidence, 2 partial evidence or an alternative
  interpretation, 1 supporting evidence.
- For `exception` questions, each excerpt covers both the rule and the
  exception clause in that chunk. If they are in different chunks, both chunks
  are labeled with grade 3. If they are non-contiguous within one chunk, see
  open decision 4.
- `no_answer` questions are checked against the whole document, not against
  retrieval output.

Suggested counts (32 in total):

| Category | Target | Minimum |
| --- | ---: | ---: |
| Ordinary answerable | 14, at least 2 per sub-type | 10 |
| Multi-clause exception | 8 | 6 |
| Ambiguous | 5 | 4 |
| Unanswerable | 5 | 4 |

With 4 to 14 questions per category, one question changes a category rate by
7 to 25 percentage points. Results are reported as counts (k of n) and
per-question outcomes. No interval or significance claim is made.

## 3. Metrics

All metrics are computed from the single run's artifacts and reported per
category with the number of questions. Sub-type results are reported as
counts and per-question rows; sub-type means are not reported.

### Retrieval

Source: `retrieval.json` (`retrieval_comparison.v1`, `retrieval_metrics.v1`),
all four modes (`dense`, `keyword`, `hybrid`, `hybrid_rerank`), k = 5.

- For ordinary, exception and ambiguous questions: Precision@5, Recall@5,
  reciprocal rank (MRR) and nDCG@5 with graded gain, as defined in
  [retrieval evaluation](../../retrieval-evaluation.md#metric-conventions-retrieval_metricsv1).
  Failed queries contribute zero. Report means, population standard
  deviations, and the counts of questions with Recall@5 = 1 and with
  reciprocal rank 0.
- Ambiguous questions are answerable in the schema and enter ranking means
  through their interpretation labels. They are reported as their own
  category, never pooled with ordinary questions.
- Unanswerable questions have no ranking metrics (`metrics: null`). Report
  their count, failures and zero-result counts. Nonempty results are expected
  and are not an error.
- Precision@5 is bounded by the number of labels; with one label the maximum
  is 0.2. Read it with Recall@5.
- Report, per question, the rank of each labeled chunk in each mode and the
  missed chunk IDs.

### Answers

Source: `report.json` (`quality_report.v1`) and `answers.json`, answer mode
`hybrid_rerank`. The code's outcome labels (`src/rag/eval/answer_metrics.py:76-82`):

| Code outcome | Meaning in this protocol |
| --- | --- |
| `answered` | Published grounded answer to an answerable question. Split into: passed proxy checks (no finding) and answered with a finding. |
| `false_answer` | Published answer to an unanswerable question |
| `false_abstention` | Withheld answer to an answerable question, including clarifications |
| `correct_abstention` | Withheld answer to an unanswerable question |
| `pipeline_error` | Generation error status, including malformed model replies |

Each abstention is also broken down by the `answer_run.v1` reason:
`model_abstained`, `unsupported_claim`, `empty_context` or
`clarification_needed` (`src/rag/pipeline/answer_service.py:114-187`).

Grounded correct is not an automated label. An `answered` case that passed the
proxy checks is reviewed against the source and the reference answer and
recorded as `correct`, `incomplete` (a clause or condition missing) or
`incorrect`, with the reviewer named (open decision 5). The automated values
are proxies and are labeled as such.

| Category | Reported |
| --- | --- |
| Ordinary | Outcome counts, abstention reasons, reviewed correct/incomplete/incorrect counts, reference token F1 and evidence completeness (proxies) |
| Exception | As ordinary, plus clause coverage (E4): every sentence fragment of every labeled excerpt appears in a supported claim citing that chunk |
| Ambiguous | `ambiguity_outcome` counts: `clarification_requested`, `supported_alternatives`, `partial_alternatives`, `no_supported_alternative`, `abstained_for_review`, `pipeline_error` (`answer_metrics.py:17-24`). Reference F1 is not reported. |
| Unanswerable | `correct_abstention`, `false_answer` and `pipeline_error` counts, abstention reasons. A clarification is counted as an abstention and listed separately. |

A clarification on an ordinary or exception question is a `false_abstention`
with reason `clarification_needed` and is counted as an unneeded clarification.

### Citations

Per category, over published claims (`summarize`, `src/rag/eval/quality_report.py:127-181`):
claim count, `citation_coverage` (every reference resolves to the packed
passage and the original chunk, page and span), `faithfulness` (the supported
fraction: valid citation and verbatim sentence support with the conflict
check), `unsupported_claim_rate`, `off_label_claims`, and
`proposed_unsupported_rate` over proposed claims. Null when there are no
claims. Text support is not answer correctness.

### Latency

Retrieval p50/p95/p99 per mode (`retrieval.json`, mixed cold and warm) and
answer-stage p50/p95 from `answers.json` `latency_ms`. Context only, on the
macOS host. No gate and no comparison with the Windows reference host.

## 4. Single run and operational failures

The run is one invocation of:

```sh
uv run --locked --extra dev python -m rag.pipeline.evaluation_pipeline run --manifest <S7 manifest> --dataset-pin <S7 pin> --index <S7 index> --collection <collection> --model-file <GGUF> --runtime-version <llama.cpp build> --split test
```

It retrieves every question in all four modes from one index snapshot and
generates one answer per question from `hybrid_rerank`. No separate
`evaluate_retrieval` run, single-question replay or lab query is made on the
frozen questions before the results are published. Lab display of the
recorded run (S7-10) reads the artifacts; it does not re-query. Later live lab
queries for the manual assessment are not measurements and do not replace
run results.

A preflight failure (dataset, pin, index match or readiness) that exits before
any question is processed is not a run. Fix it and start the run.

An operational failure is caused by the execution environment, not by the
pipeline's handling of a question: the llama.cpp server unreachable or
restarted, a timeout caused by host load or sleep, a process crash, memory
exhaustion, missing cached weights, disk or permission errors. Model or
pipeline behavior is never operational: malformed or schema-invalid replies
(`reply_validation`), unknown citations (`citation_mapping`), guardrail
withholding, abstentions, clarifications or wrong answers. Those are results.
A nonzero exit code alone does not establish an operational failure, because
the runner also exits 1 for a malformed model reply.

When an operational failure occurs:

1. Keep the run folder and logs. Record the run ID, affected question IDs,
   stage, error type and message, and the cause.
2. The owner confirms the classification before a rerun.
3. Fix only the environment. Commit, configuration, model digest, index and
   dataset fingerprints must match; compare the two `config.json` files.
4. Rerun the complete command once with a new run ID. The reported run is the
   first run without an operational failure.
5. List any question whose outcome differs between the runs, apart from the
   failed questions, as a nondeterminism finding.
6. If an operational failure recurs, stop and ask the owner.

## 5. Reporting rules

- Every metric table is per category with n. An all-question value may appear
  only next to the per-category values and with its n. There is no single
  headline score.
- Every question is listed with category, sub-type, labeled pages, per-mode
  labeled ranks, answer outcome, abstention reason, finding, reviewed
  correctness, citation counts and the run ID.
- Failed, abstained and unanswerable cases stay in every table and denominator.
- Labels are never changed to match system output. If source review after the
  run finds a label error, the result is reported under the frozen label, the
  defect is recorded, and a correction goes into a new dataset version.
- The Sprint 5 benefits results may appear in a separate context table. They
  are on a different, synthetic dataset and a different host and are not a
  target. Differences are not described as improvements or regressions.
- Wording is limited to measurements on one public-domain document, n
  questions, one host and one run. No general accuracy or generalization claim.
- Proxy metrics are named as proxies. Agent review is not described as human
  review.
- The frozen questions are exposed after the run and never serve as fresh
  held-out data again.

## 6. Follow-up thresholds

Each threshold opens or extends one issue per error class with the question
IDs, run ID and evidence. A question can appear under more than one class when
its cause is uncertain. All thresholds use the `hybrid_rerank` answer run
unless stated otherwise.

| S7-08 class | Opens an issue when | Code signal |
| --- | --- | --- |
| Retrieval | Any ordinary or exception question with a labeled chunk missing from the final 5 in `hybrid_rerank` (Recall@5 < 1). Any ambiguous question with an interpretation's chunk missing. Any labeled chunk in the dense or keyword top 5 but absent from the `hybrid_rerank` top 5. Any non-operational retrieval failure. | `missed_chunks`, `retrieval_miss`, `rerank_miss`, `retrieval_error` |
| Packing | Any labeled chunk in the final 5 whose labeled excerpt is absent from the packed context | `chunking_miss` |
| Generation | Any published answer reviewed as `incorrect` or `incomplete`. Any exception answer with clause coverage < 1 confirmed by source review. Any answerable question withheld after a rejected proposal. Any non-operational `pipeline_error`. | `generation_miss`, reason `unsupported_claim`, stage `reply_validation` |
| Citation | Any published claim with an invalid or missing citation, or citing only unlabeled chunks | `citation_miss`, `uncited_claims`, `off_label_claims` |
| Clarification | Any ambiguous question answered without clarification (`partial_alternatives`, `no_supported_alternative`) or withheld without one (`abstained_for_review`). Any clarification whose wording does not distinguish the labeled interpretations. Any clarification on an ordinary or exception question. | `ambiguity_outcome`, reason `clarification_needed` |
| Abstention | Any published answer to an unanswerable question. Any ordinary or exception question withheld (`model_abstained`) with its labeled excerpt packed. | `false_answer`, `insufficient_evidence_false_negative` |

Code findings and S7-08 classes do not map one-to-one. A `false_answer` has
the code finding `generation_miss` (`quality_report.py:43-46`) but is an
abstention error here. `chunking_miss` (`quality_report.py:58-64`) is the
packing class. The rule-based finding is a starting point. The S7-08
classification is made by source span and claim.

Latency has no threshold. `supported_alternatives` on an ambiguous question
opens no issue unless open decision 2 rules otherwise.

## 7. Report schema and extensions

Reused without change:

| Contract | Location |
| --- | --- |
| `evaluation_dataset.v1`, `evaluation_dataset_pin.v1` | `src/rag/eval/dataset.py:75`, `:138` |
| `retrieval_comparison.v1`, `retrieval_metrics.v1` | `src/rag/pipeline/evaluate_retrieval.py:43`, `src/rag/eval/retrieval_metrics.py:9` |
| `quality_report.v1`, `quality_baseline.v1`, `quality_config.v1` | `src/rag/eval/quality_report.py:225`, `:116`, `src/rag/pipeline/evaluation_pipeline.py:211` |
| `answer_run.v1` | `src/rag/pipeline/answer_service.py:37` |
| Run command | `python -m rag.pipeline.evaluation_pipeline run` (`evaluation_pipeline.py:241-312`) |

`evaluation_pipeline compare` is not used: there is no Sprint 7 baseline to
gate against.

Required before the freeze (E1, E2) or before the run (E3, E4). Each is
implemented in its own reviewed change with tests on hand-computable fixtures.
None changes retrieval, packing, prompts, guardrails or generation.

| ID | Gap in current code | Extension |
| --- | --- | --- |
| E1 | `category` accepts only `semantic`, `exact_term`, `acronym`, `ambiguous`, `no_answer` (`dataset.py:42`) | Add `exception`, `numeric_limit` and `negative_answer` in a new `evaluation_query.v2`, with v1 records still accepted. Adding a field or default to v1 would change the hashes of existing records and invalidate `configs/evaluation/benefits-v1.pin.json`. |
| E2 | A manifest needs at least one `dev` question (`dataset.py:92-100`). Both CLIs (`evaluate_retrieval.py:283`, `evaluation_pipeline.py:275`) and the lab (`src/rag/lab/service.py:82`) load without a test-only option. | An explicit test-only opt-in, mirroring `allow_dev_only`, available to the validator, both CLIs and the lab |
| E3 | Reports aggregate across categories. `Case` has no category or abstention reason. `summarize` pools all non-ambiguous answerable questions as ordinary (`quality_report.py:135`). `aggregate` has no category grouping (`retrieval_runner.py:85`). | A read-only report command that joins a published run folder with the pinned dataset by `query_id` and writes a versioned `category_report.v1` (JSON and Markdown) with the section 3 tables and per-question rows. Its all-question totals must equal `report.json` and `retrieval.json`, which is checked against the Sprint 5 development runs. Run artifacts and existing contracts stay unchanged. |
| E4 | Evidence completeness requires a whole excerpt inside one claim (`answer_metrics.py:121-127`), so a multi-sentence rule and exception never count as covered | Clause coverage in E3 for `exception` questions, reusing the per-sentence fragment rule for ambiguous alternatives (`answer_metrics.py:130-146`) |

The alternative to E3 is `quality_report.v2` with `category` and `reason` on
each case. It changes the run path and the Sprint 5 baselines' contract, so the
read-only command is preferred.

## 8. Open decisions for the owner

1. Sprint-start commit: confirm `f74a469`, and whether S7-09 may merge before
   the run or the run must precede it.
2. Ambiguous success: does a fully supported answer covering every
   interpretation (`supported_alternatives`) count as success, or is only an
   explicit clarification (`clarification_needed`) acceptable?
3. Target and minimum counts per category, and whether an exception that is
   also a numeric limit needs a second label (a multi-valued `features` field
   instead of one primary category).
4. Exception labels where the rule and exception are non-contiguous in one
   chunk: label the covering span, drop the question, or extend evidence to
   several excerpts per chunk.
5. Who performs the correctness review of published answers (owner, or agent
   with owner confirmation), and whether it happens before or after the
   S7-08 classification.
6. Schema route: `evaluation_query.v2` (proposed) or widening the v1 category
   set in place.
