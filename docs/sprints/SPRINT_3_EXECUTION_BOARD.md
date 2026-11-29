# Sprint 3 Execution Board

Goal: implement hybrid retrieval (dense + keyword) and cross-encoder reranking with measurable retrieval quality improvements.

Duration: 3-4 days

Suggested GitHub labels: `sprint-3`, `retrieval`, `reranking`, `evaluation`, `performance`

## Current Issue Mapping

The live GitHub issues expanded and renumbered the original plan below. Use this
mapping for current development; the older ticket backlog remains design context.
Sprint 3 is complete. The owner accepted the agent-run lab check and waived a
separate manual assessment. The selected FMLA profile passed all four held-out
gates. [Sprint sign-off](../sprint3-validation.md) · [Sprint 4 board](SPRINT_4_EXECUTION_BOARD.md)

| Live ticket | GitHub issue | Status / next step |
| --- | --- | --- |
| S3-00 through S3-06 | #31 through #37 | Closed; model choices, contracts, config, normalization, dense and keyword retrieval implemented on dev |
| S3-07: RRF fusion and candidate assembly | [#38](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/38) | Implemented on dev with deterministic tests |
| S3-08: Cross-encoder reranker | [#39](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/39) | Complete: pinned real-model integration test passed offline on Windows |
| S3-09: Retrieval service and CLI | [#40](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/40) | Implemented on dev with a read-only shared snapshot, JSON output, and stage logs |
| S3-10: Evaluation dataset | [#41](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/41) | All 28 synthetic questions have accepted source-label reviews as of 2026-11-29 |
| S3-11: Metrics and comparison runner | [#42](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/42) | Implemented on dev: four modes, ranking metrics, failure records, latency percentiles, and versioned reports |
| S3-12: Tune defaults and quality gates | [#43](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/43) | Complete. The shared-first FMLA profile passed held-out candidate recall, ranking, latency and failure gates. |
| S3-13: Regression tests and documentation | [#44](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/44) | Regression, reproduction, troubleshooting and Sprint 4 contract checks complete. |

At the initial implementation checkpoint, 454 default tests passed, two opt-in tests skipped, 93.03%
coverage; both pinned real-model integration tests separately passed offline.
Ruff, formatting, strict mypy, noop, hash smoke, and the documented real-PDF
semantic-index/strict-query workflow passed on Windows/Python 3.12.13. The new
gates explicitly reject held-out reranking regression. The eight-configuration
development experiment and repeat selected 10/5/60/10/5, but held-out MRR fell
from 0.939394 to 0.931818. Candidate recall and the observed local latency budget
pass. Do not promote defaults or declare Sprint 3 quality complete. See
[Sprint 3 evidence and next steps](../sprint3-validation.md).

The owner confirmed that Sprint 3 must remain open for quality validation.
The [28-question review worksheet](../benchmarks/s3-label-review.csv) records
the completed synthetic v1 review. All seven FMLA development questions received a
human decision. Five requested changes. Codex source-checked the revised passages.
On ten FAQ-derived test questions, reranking improved and met the latency budget.
Hybrid candidate recall trailed dense retrieval, leaving #43 open.
[Validation report](../benchmarks/fmla-faq-validation/README.md)

The subsequent full-union FMLA profile passed candidate retention, reranking
gain and query failure gates on fresh questions. Held-out p95 was 465.5 ms
against the 400 ms budget. #43 remains open on latency.
[Follow-up validation](../benchmarks/fmla-union-validation/README.md)
GitHub Actions [run 38401339818](https://github.com/Mustafa777Xo/doc-grounded-rag/actions/runs/38401339818)
passed Ubuntu, macOS, and Windows checks for `9df10cb`; this does not waive #43.

## Historical implementation checkpoints

The following entries describe validation at the time of each implementation,
including then-uncommitted work and then-unrun model checks. Current state is
recorded above.

Issue #38 validation on Windows/Python 3.12.13: 29 fusion tests; the full gate
passed with 304 tests passing, one cached-model integration test skipped, and
92.34% coverage. Ruff, strict mypy, noop, and the idempotent indexing smoke also
passed. No model quality claim follows from these offline tests.

Issue #39 validation on Windows/Python 3.12.13: 27 reranker unit tests; the full
gate passed with 331 tests passing, two cached-model integration tests skipped,
and 92.13% coverage. Ruff, strict mypy, and noop passed. A separate offline check
with a tiny temporary BERT model verified the installed CrossEncoder API, finite
scores, pair batching, and actual truncation from 84 to 16 tokens. The pinned
reranker weights were absent from the default cache; its marked semantic smoke
test remains unrun. Both #38 and #39 remain local, uncommitted changes.

Issue #40 validation on Windows/Python 3.12.13: 23 service/CLI tests; the full
gate passed with 354 tests passing, two cached-model integration tests skipped,
and 92.64% coverage. Ruff, strict mypy, noop, and the extended indexing/retrieval
smoke passed. Checks cover the CLI subprocess, JSON/stdout separation, stage
errors, model mismatch, filters, empty results, explicit reranker fallback,
strict mode, and consistent snapshot reads during an index update. The POSIX
make wrapper was added but not executed on this Windows host. Issues #38-40
remain local, uncommitted changes; no GitHub issues have been closed.

Issue #41 validation on Windows/Python 3.12.13: 41 dataset tests; the full gate
passed with 395 tests passing, two cached-model integration tests skipped, and
92.47% coverage. Ruff and strict mypy passed, including the fixture builder.
Checks cover malformed records, unknown/stale chunk IDs, evidence excerpts,
duplicate queries, declared group leakage, fingerprint drift, portable line
endings, and deterministic rebuilding from a different working directory.
The fixture has 28 assistant-authored questions over 14 synthetic pages, with
16 development and 12 test records; human label review is pending. No semantic
model comparison has been run. See [dataset documentation](../retrieval-evaluation.md).
Issues #38-41 remain local and uncommitted; #42 is next.

Issue #42 validation on Windows/Python 3.12.13: 41 new metric/runner tests;
the full gate passed with 436 tests passing, two cached-model integration tests
skipped, and 92.96% coverage. Ruff, strict mypy, noop, and the existing
indexing/retrieval smoke passed. Tests cover hand-calculated ranking metrics,
four-mode routing and budgets, repeatable rankings, versioned reports, snapshot
consistency during index mutation, no-answer/zero-result accounting, strict
reranker failures, and CLI subprocess execution from a different directory.
Real BM25 is exercised; semantic comparisons use hash embeddings and a fake
scorer, so they do not establish model quality. Issues #38-42 remain local and
uncommitted; no GitHub issues were closed. Next: #43 model-backed comparisons
and measured default tuning. See [evaluation commands](../retrieval-evaluation.md).

## Playground and manual-assessment checkpoint

The owner-authorized local Headless UI lab is implemented: four-mode query
comparison, evidence inspection, source label review, and persistent manual
assessments/export. Validation: 471 Python tests passed, two opt-in skips,
92.45% coverage; seven Chromium checks and a live real-model browser comparison
passed on Windows. Human manual assessment and #43 quality sign-off remain open.

From Sprint 3 onward, the owner requires the smallest useful local Headless UI
lab extension for each sprint, followed by a recorded human manual assessment.
Follow [the shared lab workflow](../lab.md#required-checkpoint-at-every-sprint-end).
Automated browser checks and model smoke runs do not replace human assessment or
that sprint's quality criteria. Record defects against exact run artifacts and
carry their issue links into the sign-off record.

## Scope Boundaries

- In scope: query processing, dense retrieval integration, keyword retrieval integration, score fusion, candidate assembly, reranking, retrieval metrics.
- Out of scope: grounded generation logic (Sprint 4), full answer correctness evaluation (Sprint 5), production scaling optimizations.

## Assumptions and Risks

- Assumption: Sprint 2 already provides indexed chunk embeddings and a queryable vector store.
- Assumption: Sprint 1 chunk metadata is stable and citation-ready.
- Risk: poor fusion strategy can degrade quality versus single retriever.
- Risk: cross-encoder latency can exceed acceptable query budget.
- Risk: score calibration mismatch between dense and BM25 channels.
- Risk: retrieval returns topically relevant but citation-weak chunks.

## Proposed File Structure Additions (on top of previous sprints)

```text
doc-grounded-rag/
  src/
    rag/
      retrieve/
        query.py
        dense_retriever.py
        keyword_retriever.py
        fusion.py
        candidate_builder.py
        service.py
      rerank/
        cross_encoder.py
        calibrator.py
        service.py
      eval/
        retrieval_metrics.py
        retrieval_runner.py
      pipeline/
        retrieve_rerank_pipeline.py
  tests/
    fixtures/
      queries/
        retrieval_eval_set.jsonl
    test_dense_retriever.py
    test_keyword_retriever.py
    test_fusion.py
    test_reranker.py
    test_retrieve_rerank_pipeline.py
    test_retrieval_metrics.py
  docs/
    retrieval-and-reranking.md
```

## Ticket Backlog (Task-by-Task)

### S3-01 - Define retrieval and rerank contracts

- Type: `architecture`
- Dependencies: Sprint 1 and 2 contracts
- Tasks:
  - finalize query contract (`query_id`, `text`, optional filters)
  - finalize retrieval candidate contract (`chunk_id`, `scores`, `retriever_source`, metadata)
  - finalize reranked result contract (`rank`, `rerank_score`, evidence fields)
- Definition of Done:
  - schemas are explicit and type-checked
  - contract tests include invalid score/metadata cases
  - docs include one example for pre-rerank and post-rerank payloads

### S3-02 - Implement query preprocessing and normalization

- Type: `backend`
- Dependencies: S3-01
- Tasks:
  - implement query cleaner (whitespace, punctuation normalization)
  - add optional stopword and query expansion hooks (off by default)
  - ensure preprocessing is deterministic and logged
- Definition of Done:
  - identical input query produces identical normalized query
  - preprocessing decisions are visible in debug logs
  - tests cover empty/short/noisy query edge cases

### S3-03 - Implement dense retriever integration

- Type: `backend`
- Dependencies: S3-01, Sprint 2 index
- Tasks:
  - implement vector retrieval adapter using existing embedding/index layer
  - support configurable `top_k_dense` and metadata filters
  - return calibrated dense scores and provenance metadata
- Definition of Done:
  - retriever returns deterministic ranked candidates for fixed index/query
  - empty-index and no-hit scenarios handled explicitly
  - tests validate ranking stability and filter behavior

### S3-04 - Implement keyword retriever integration

- Type: `backend`
- Dependencies: S3-01
- Tasks:
  - implement BM25 or equivalent keyword retriever over chunk text
  - support configurable `top_k_keyword` and same metadata filters
  - expose lexical match diagnostics (matched terms, raw score)
- Definition of Done:
  - keyword retriever returns reproducible ranking for fixed corpus/query
  - no-hit cases are explicit and non-fatal
  - tests cover term mismatch, casing, and punctuation behavior

### S3-05 - Implement fusion and candidate assembly

- Type: `backend`
- Dependencies: S3-03, S3-04
- Tasks:
  - implement fusion strategy (RRF recommended for MVP)
  - deduplicate by `chunk_id` and preserve source score components
  - implement candidate budget (`top_n_for_rerank`) with explainable tie-breakers
- Definition of Done:
  - fused output contains traceable score breakdown per candidate
  - deduplication is correct across retriever sources
  - tests verify fusion math and tie-break determinism

### S3-06 - Implement cross-encoder reranker

- Type: `backend`
- Dependencies: S3-05
- Tasks:
  - implement reranker adapter for query-candidate pair scoring
  - support batch scoring and configurable max sequence length
  - include graceful fallback when reranker is unavailable
- Definition of Done:
  - reranker produces stable ranking for fixed model/version
  - latency and batch stats are logged per query
  - fallback path is tested and clearly surfaced in logs/results

### S3-07 - Build retrieve+rereank pipeline command

- Type: `backend`
- Dependencies: S3-02, S3-03, S3-04, S3-05, S3-06
- Tasks:
  - orchestrate normalize -> dense+keyword -> fuse -> rerank
  - expose CLI command for single query and batch query file
  - emit stage-wise timings and candidate counts
- Definition of Done:
  - one command returns reranked evidence set for query input
  - output includes enough metadata for downstream citation usage
  - failure modes are explicit (index unavailable, reranker unavailable, empty results)

### S3-08 - Implement retrieval evaluation harness

- Type: `evaluation`
- Dependencies: S3-07
- Tasks:
  - implement metrics: `Recall@k`, `Precision@k`, `MRR` (optional `nDCG@k`)
  - define eval dataset format for query-to-relevant-chunk mapping
  - add runner to compare dense-only, keyword-only, and hybrid+rereank modes
- Definition of Done:
  - evaluation runner outputs per-query and aggregate metrics
  - comparison table shows whether hybrid+rereank beats baselines
  - tests validate metric calculations on small synthetic fixtures

### S3-09 - Tune retrieval defaults and quality gates

- Type: `evaluation`
- Dependencies: S3-08
- Tasks:
  - tune key parameters (`top_k`, fusion weights or RRF k, rerank cutoff)
  - set minimum acceptance thresholds for Sprint 3 metrics
  - document configuration and tradeoffs
- Definition of Done:
  - baseline config is committed with rationale
  - thresholds are encoded in eval checks or CI gate
  - tuning notes capture winning config and known failure queries

### S3-10 - Document retrieval/reranking design and known limits

- Type: `docs`
- Dependencies: S3-07, S3-08, S3-09
- Tasks:
  - write `docs/retrieval-and-reranking.md`
  - update `README.md` with query/eval commands
  - document known limits (acronyms, table-heavy content, ambiguous queries)
- Definition of Done:
  - another engineer can run retrieval eval end-to-end from docs
  - design choices and tradeoffs are clearly justified
  - all documented commands are validated locally

## Execution Order

1. S3-01
2. S3-02
3. S3-03 + S3-04 (parallel)
4. S3-05
5. S3-06
6. S3-07
7. S3-08
8. S3-09
9. S3-10

## Sprint 3 Exit Criteria

- Hybrid retrieval and reranking pipeline is fully runnable for single and batch queries.
- Retrieval outputs are traceable and compatible with citation requirements.
- Offline metrics are reproducible and demonstrate quality gains over baseline modes.
- Latency and failure behaviors are observable and explicitly handled.
- Documentation is complete for handoff and future tuning.

## Suggested Ticket Template

```md
Title: [S3-XX] <short task title>

Context
- Why this task exists
- Which module(s) it affects

Implementation Notes
- Files to create/update
- Key design constraints

Definition of Done
- [ ] DoD item 1
- [ ] DoD item 2
- [ ] DoD item 3

Validation
- Commands run:
  - `make lint`
  - `make test`
  - `<retrieve command>`
  - `<retrieval eval command>`
```
