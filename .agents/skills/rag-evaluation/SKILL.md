---
name: rag-evaluation
description: Build or run retrieval and grounded-answer evaluations for doc-grounded-rag, including benchmark schemas, ranking metrics, citation checks, abstentions, and reproducible experiment comparisons.
---

# Evaluate doc-grounded-rag

Locate the repository and read the relevant Sprint 3, 4, or 5 execution board.
Inspect `src/doc_grounded_rag/eval`, the retrieval/generation contracts, and existing fixtures
before choosing an evaluation interface. The initial evaluator is a no-op; do
not interpret its counters as measured answer quality.

## Dataset and run integrity

- Use domain questions with relevance labels and source evidence, including
  answerable, ambiguous, and unanswerable cases. Validate query/chunk references
  before a run. Do not silently manufacture gold labels from the system output.
- Version the corpus, chunking configuration, labels, and dev/test split. Tune on
  the development split and report held-out performance separately.
- Persist dataset/corpus identifiers, model revisions, configuration, raw
  outputs, and per-query metrics for each run. Use ignored local data storage for
  private source documents and generated artifacts.
- Test metric arithmetic on small hand-computable fixtures. Specify how empty
  relevance sets, duplicate hits, tied scores, and fewer than k hits are handled.

## Measure the right behavior

- Compare dense-only, keyword-only, hybrid, and hybrid-plus-reranker with the
  same corpus/questions and explicit candidate/context budgets.
- Report Precision@k, Recall@k, and MRR; add nDCG only when graded relevance or
  the experiment warrants it. Track latency alongside quality.
- Separate citation validity (IDs and page mapping), citation coverage, factual
  support by the cited text, and answer correctness. These are different checks.
- Include out-of-context citation IDs, unsupported claims with valid IDs,
  evidence truncation, conflicting passages, and document-borne instructions in
  grounded-answer tests.
- Report correct abstentions and false abstentions separately. Provider errors
  are failures, not evidence of successful abstention.
- Label automated faithfulness measures as proxies. Document model-judge
  configuration and limitations if a local judge is used; do not add a hosted
  judge silently to this local-model project.

## Compare and diagnose

Pin a baseline and report per-query and aggregate differences. Set regression
thresholds from a measured baseline and product requirements, not invented
targets. Use uncertainty summaries when sample size and variability warrant them.

Classify failures by chunking, retrieval, reranking, generation, citation, or
incorrect abstention, retaining evidence and allowing ambiguous classification.
Do not call a changed model an improvement until the benchmark supports it.
Hash/mock providers can validate orchestration and determinism, but cannot
establish semantic retrieval or generation quality.
