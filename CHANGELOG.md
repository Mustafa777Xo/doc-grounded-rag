# Changelog

## v0.3.0 — 2026-12-27

One command sets up and opens the app, and a rebuilt answer stage withholds
fewer answerable questions
([measurements](docs/benchmarks/answer-stage/README.md)). The rebuild
followed Sprint 7, which measured v0.2.0 on a document it had never seen: no
false answers, but usable answers to only 9 of 26 answerable questions
([results](docs/benchmarks/s7-doi-telework/results.md)). The new answer stage
has been measured on development questions only, not on a fresh document.
Retrieval results are unchanged.

### Breaking

- The recommended answer model is now Qwen3-4B-Instruct-2507 Q4_K_M (2.5 GB).
  The earlier 1.5B model withholds most answers with the new prompt. Answers
  take roughly twice as long.
- `ModelReply` holds a stated fact, a result and sentence numbers instead of
  claim text. `GroundedPrompt` carries the numbered `quotes` and always has a
  response schema. `LocalChatProvider.json_output` is removed, and answer
  records use `answer_run.v2` without `focused_quote_used`.

### Changed

- The model points at numbered sentences from all packed passages and the
  application publishes them exactly. This replaces the free-form draft, the
  second attempt on the leading passage and its relevance verdict.
- Headings, questions, cross-references and clipped fragments cannot be
  published, and an answer can combine a rule with its condition.
- A question that does not say which case it means can get a specific
  clarifying question.
- The default generation timeout is 180 s, for CPU-only machines.
- An answer whose quotes seem to be about something other than the question is
  shown with a warning in `caution`. It adds two short model calls. Quality
  reports count false answers shown with a warning separately.

### Fixed

- Loading the cached embedding and reranker models no longer contacts Hugging
  Face. `transformers` looked up the model name on every load, which could hold
  up the first question for many minutes on a poor connection. No document
  text was sent.

### Added

- `scripts/start.py` sets up and opens the app with one command. It downloads
  the pinned models, llama.cpp and Node.js, builds the UI, indexes the sample
  document and runs the answer model while the app is open.
- Agent-drafted question sets on IRS Publications 526 (102 questions) and 503
  (40), and FAA AC 107-2A (32).
- Evaluation questions accept an `exception` category, and quality reports
  include a per-category table (`by_category`).
- `doc_grounded_rag.eval.fixture` resolves page-and-quote labels to chunks and
  writes validated datasets; both fixture builders use it.
- A public-domain corpus (DOI Personnel Bulletin 25-01, 65 chunks) with its
  builder, and 33 owner-accepted questions frozen by
  `configs/evaluation/doi-telework-v1.pin.json` before any run.
- The lab's **Evaluations** tab shows a run's results by question category
  and opens a question of the served dataset in the Playground.

### Verified

On an Apple M2 Mac with 8 GB of memory, 2026-12-27:

- `scripts/dev.py release`: 639 Python tests passed, two opt-in model tests
  skipped, 91% coverage, and 15 browser tests. Both model tests pass
  separately with the network blocked.
- `scripts/dev.py demo` with the pinned 4B model: 16 of 16 questions, no false
  answers and no regressions against the pinned baseline.
- `scripts/start.py` from a fresh clone with empty caches, then again with
  internet access cut off.
- The wheel in a clean Python 3.12 environment: all eight commands start, and
  ingest, index and retrieve return the correct passage.

Not tested: a first run of `scripts/start.py` on Windows or Linux.

## v0.2.0 — 2026-12-08

Packages the project as a reusable Python library. Pipeline behavior,
models, defaults and evaluation results are unchanged from v0.1.0.

### Breaking

- **The import package is renamed from `rag` to `doc_grounded_rag`**, so it
  matches the distribution name and cannot collide with the unrelated `rag`
  project on PyPI. Update imports (`from doc_grounded_rag.retrieve import …`)
  and module commands (`python -m doc_grounded_rag.pipeline.ingest`). Logger
  names move from `rag.*` to `doc_grounded_rag.*`.

### Added

- MIT [license](LICENSE).
- Package metadata: description, README as the long description, author,
  SPDX license expression, keywords, classifiers and project URLs.
- Console commands: `dgrag-ingest`, `dgrag-index`, `dgrag-retrieve`,
  `dgrag-answer`, `dgrag-evaluate`, `dgrag-evaluate-retrieval`,
  `dgrag-validate-dataset` and `dgrag-ops`.
- `dgrag-ops prefetch` downloads the configured embedding and reranker
  revisions, and only the files the offline loaders read. It replaces the
  development script as the documented way to populate the model cache; the
  script's `prefetch` now delegates to it. Model-loading and readiness errors
  point to it, so they no longer name a script missing from installed copies.
- `huggingface-hub` is declared as a direct dependency (it was imported but
  only installed transitively).
- `py.typed`, so type checkers use the package's annotations.
- README section on installing the wheel and downloading the pinned models.

### Verified

- `scripts/dev.py check` and `noop` pass on Windows after the rename.
- The wheel installed into a clean Python 3.12 environment outside the
  repository; all eight commands start, and `dgrag-ingest` → `dgrag-index`
  → `dgrag-retrieve` returned the correct top passage on the sample policy
  PDF with the cached real models.

## v0.1.0 — 2026-12-07

First tagged release. It closes the project at the end of Sprint 6 and the
post-Sprint-6 lab close-out. Sprint 7 (generalization to an unseen document)
was not run; see [What this release does not show](#what-this-release-does-not-show).

### What it is

A local, single-user RAG pipeline for text-based PDFs in one domain. It answers
questions only from retrieved passages and cites the source page and character
range of every claim. Retrieval and generation run on the local machine after
the pinned models are downloaded.

### Included

- **Ingestion and chunking (Sprints 1, post-6).** Page-level PDF extraction,
  deterministic chunks whose text equals `page.text[char_start:char_end]`, and
  stable chunk IDs. Uploaded PDFs use sentence boundaries, a 160-character
  minimum and drop passages made only of running headers or footers.
- **Indexing (Sprint 2).** Pinned local SentenceTransformer embeddings in
  SQLite with idempotent writes; reindexing unchanged sources writes nothing.
- **Retrieval (Sprint 3).** Dense, BM25 keyword, RRF hybrid fusion and a local
  cross-encoder reranker, with per-channel rank provenance and an explicit
  fallback when the reranker is unavailable. Defaults: 20/20/60/20/5.
- **Grounded answers (Sprint 4).** A loopback llama.cpp server
  (Qwen2.5-1.5B-Instruct Q4_K_M, alias `rag-local`) generates claims; each
  claim is checked against its cited passage. Insufficient evidence, requests
  for clarification and generation failures are reported as distinct outcomes.
- **Evaluation (Sprints 3, 5).** Strict dataset validation, Precision@k,
  Recall@k, MRR, nDCG@k, latency percentiles, paired baseline deltas, pinned
  datasets and versioned reports.
- **Operations (Sprint 6).** `scripts/dev.py health`, `demo` and `release`,
  stage deadlines, component readiness probes and an
  [operations runbook](docs/operations-runbook.md).
- **Lab.** A loopback React/Headless UI playground: retrieval-method
  comparison, passage inspection, answer generation with citations, evaluation
  runs, label review, manual assessments and PDF upload workspaces.

### Evidence

- Release replay on the benefits development set (Sprint 6, `deee96a`,
  Windows reference laptop): 16 questions, 12 grounded answers, two
  clarifications, two correct abstentions, zero operational errors; median
  query 9.73 s, p95 12.34 s. See [Sprint 6 release evidence](docs/benchmarks/s6-release/README.md).
- Post-Sprint-6 lab close-out and agent assessment:
  [close-out record](docs/benchmarks/post-s6-lab/README.md).
- v0.1.0 release gate (`scripts/dev.py release`) and benchmark replay
  (`scripts/dev.py demo`) at the tagged commit: see
  [v0.1.0 release check](docs/benchmarks/v0.1.0-release/README.md).

### What this release does not show

- **Generalization.** All answer-quality numbers come from questions that were
  available during development. The system has not been measured on a
  document it has never seen. The draft protocol for that measurement is kept
  at [docs/benchmarks/s7-generalization/protocol.md](docs/benchmarks/s7-generalization/protocol.md);
  it was not approved or frozen.
- **Scope.** Text PDFs only (no OCR), one domain, single-turn questions, one
  local user. The lab binds to loopback and is not a hosted application.
- **Self-contained install.** Model weights, the llama.cpp runtime and indexes
  stay machine-local. Follow the [demo guide](docs/demo-guide.md) to set them up.

See [limitations and roadmap](docs/limitations-and-roadmap.md).
