# Sprint 7 generalization protocol

This protocol was committed on 2026-12-05, before any Sprint 7 question
existed. It measures how the unchanged pipeline performs on a document it has
never seen. It is a measurement, not a tuning experiment.
[Sprint 7 board](sprints/SPRINT_7_EXECUTION_BOARD.md)

## Pipeline under test

- Retrieval and generation behave as on `main` at the sprint start
  (`f74a469`), now packaged as v0.2.0: pinned embedding and reranker revisions, the standard chunking
  policy (512 target, 64 overlap, 768 hard maximum) and the application
  defaults of 20 dense, 20 keyword, RRF 60, 20 reranked and 5 final results.
- Sprint 7 adds reporting only: the `exception` question category and
  per-category summaries in quality reports. Each run records its source hash
  (`rag_source_sha256`), so any behavior change would be visible.
- Answers come from Qwen2.5-1.5B-Instruct Q4_K_M (SHA-256
  `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`) in
  llama.cpp `b12857-2f94007cc`, CPU only (`--n-gpu-layers 0`), 4096-token
  context, on an Apple M2 with 8 GiB RAM running macOS 26.2.

## Document and questions

The source is a public-domain U.S. federal policy PDF outside the benefits and
leave domains, committed with its URL, retrieval date, SHA-256 and page count.

Questions are drafted from the extracted source text only. Retrieval and
generation are not run on them until the owner has reviewed every question and
the manifest pin is committed. The target composition is:

| Category | Held-out questions | Meaning |
| --- | ---: | --- |
| `exact_term` | 6 | Uses the document's own wording |
| `semantic` | 6 | Paraphrases a rule in everyday language |
| `acronym` | 4 | Depends on a defined term or abbreviation |
| `exception` | 6 | The answer depends on a condition, exclusion or multi-clause rule |
| `ambiguous` | 4 | Has more than one supported reading and needs clarification |
| `no_answer` | 4 | The document does not answer it |

Paraphrases of the same rule share a `group_id`. Every positive label has an
exact evidence excerpt. Three extra development questions check the new
corpus's indexing and evaluation wiring. They are never reported as results and
never select a configuration.

## Single run

1. Index the frozen corpus with the pinned embedding model.
2. Run `doc_grounded_rag.pipeline.evaluate_retrieval` on the held-out split for all four
   modes at k = 5.
3. Run `doc_grounded_rag.pipeline.evaluation_pipeline run --split test` with
   `hybrid_rerank` and the pinned answer model.
4. Keep every case, including failures, abstentions and no-answer questions.

A rerun is allowed only after an operational failure such as a stopped model
server, and both runs are recorded. A wrong answer is a result, not a failure.

## Reporting

- Retrieval: Precision@5, Recall@5, MRR and nDCG@5 for each mode, with sample
  counts and per-question ranks. No-answer questions are counted separately.
- Answers: the quality report's per-category table, plus faithfulness,
  citation coverage, off-label claims, false answers, false abstentions,
  clarifications and pipeline errors.
- `exception` answers are also read manually against the labeled excerpt for
  omitted conditions, because token overlap cannot detect a missing exception.
- The benefits development results (MRR 1.000, no false answers) are context
  for one familiar document, not a target. Small categories are reported as
  counts, not percentages alone.

## Follow-up rules

Open an issue, citing question and run IDs, for each failure class that occurs
on the held-out split:

- a labeled passage missing from the hybrid + reranker top 5
- a false answer on a `no_answer` question, or a false abstention on an
  answerable one
- an unsupported, uncited or off-label claim
- an `exception` answer that omits its condition
- an ambiguous question answered without clarification or alternatives
- a pipeline error

Labels are never edited to match system output. Fixes belong to a later
development experiment. These questions are exposed after the run and can
never be used as fresh held-out data again.

## Change record

- 2026-12-26: ported onto v0.2.0. Module names in the run steps changed from
  `rag` to `doc_grounded_rag`. No rule changed. Since `f74a469` the runtime
  code differs only by the package rename, re-wrapped imports, one
  model-loading error message and the `dgrag-ops prefetch` helper; the
  65-chunk corpus rebuilds identically. Before the frozen run, the benefits
  development benchmark is replayed on the run commit and host.
- The protocol and the drafted questions existed only on the macOS host
  between 2026-12-05 and 2026-12-26. A separate, longer
  [draft](benchmarks/s7-generalization/protocol.md) written on the Windows
  host was never approved and is not in force. The owner may adopt any of its
  rules before the freeze; a change after the freeze is recorded here with
  its date and reason.
