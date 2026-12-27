# doc-grounded-rag

A modular retrieval-augmented generation (RAG) system for querying company
knowledge stored in PDF documents.

The system ingests PDFs, extracts and chunks content with metadata, indexes it
using embeddings, retrieves and reranks relevant context, and generates answers
grounded only in retrieved evidence. Answers include citations to source
documents and pages.

## Scope

- Single-domain document corpus
- PDF input only for v1
- Local-first development
- Retrieval and generation run locally after the pinned models are downloaded
- Retrieval quality and grounded generation are the main product goals

## Architecture

The following documents describe the pipeline and its quality gates.

- [Architecture](docs/architecture.md)
- [Ingestion and chunking](docs/ingestion-and-chunking.md)
- [Embeddings and indexing](docs/embeddings-and-indexing.md)
- [Retrieval, fusion, and cross-encoder reranking](docs/retrieval-and-reranking.md)
- [Grounded answer and citation contract](docs/grounded-generation-and-citations.md)
- [Retrieval evaluation dataset](docs/retrieval-evaluation.md)
- [Sprint 3 reproduction, measurements, and remaining quality gate](docs/sprint3-validation.md)
- [Sprint 0 execution board](docs/sprints/SPRINT_0_EXECUTION_BOARD.md)
- [ADR 0001: System boundaries](docs/decisions/0001-system-boundaries.md)

The pipeline follows these steps.

1. Ingest PDF documents
2. Extract text and attach page-level metadata
3. Split text into traceable chunks
4. Index chunks and embeddings
5. Retrieve relevant chunks
6. Rerank retrieved chunks
7. Generate a grounded answer
8. Return the answer with citations

The local playground lets you compare retrieval methods, inspect cited source
passages, review evaluation runs and diagnose unavailable dependencies.

## Status

**v0.3.0** (2026-12-27) sets up and opens the app with one command and
rebuilds the answer stage. v0.4.0 is [planned](docs/limitations-and-roadmap.md#planned-for-v040).
See the [changelog](CHANGELOG.md) for what each release includes, its
evidence, and what it does not show. MIT licensed.

## Start the app

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git,
clone this repository, then run one command from its folder:

```sh
uv run --locked python scripts/start.py
```

Open the printed address, choose **Upload PDF** and ask a question. Press
Ctrl+C to stop. The first run downloads the pinned models, llama.cpp and
Node.js (about 3 GB), builds the app and indexes a sample document. Use the
same command every time: later runs skip what is already there and work
offline. [What it sets up, and troubleshooting](docs/lab.md#start-with-one-command)

## Install as a package

Download the wheel from the [latest release](https://github.com/Mustafa777Xo/doc-grounded-rag/releases/latest)
and install it with Python 3.11 or 3.12:

```sh
pip install doc_grounded_rag-0.3.0-py3-none-any.whl
```

The package loads its embedding and reranker models from the local Hugging
Face cache only. Download the pinned revisions once:

```sh
dgrag-ops prefetch
```

Then ingest a PDF, index it and retrieve cited passages:

```sh
dgrag-ingest --input policy.pdf --output data/chunks.jsonl
dgrag-index --chunks data/chunks.jsonl --index data/index.sqlite --collection policy
dgrag-retrieve --query "When must claims be filed?" --index data/index.sqlite --collection policy
```

| Command | Purpose |
| --- | --- |
| `dgrag-ingest` | Parse PDFs and write traceable chunks (JSONL) |
| `dgrag-index` | Embed chunks into a local SQLite index; unchanged chunks are not rewritten |
| `dgrag-retrieve` | Hybrid (dense + BM25) retrieval with cross-encoder reranking and per-channel rank provenance |
| `dgrag-answer` | Grounded, claim-checked answers via a local llama.cpp server ([setup](docs/grounded-generation-and-citations.md#run-the-answer-pipeline)) |
| `dgrag-evaluate`, `dgrag-evaluate-retrieval`, `dgrag-validate-dataset` | Evaluation runs, retrieval comparisons and dataset validation |
| `dgrag-ops` | `prefetch` pinned models, `health` readiness check, and the `demo` benchmark replay (needs a checkout) |

Each command accepts `--help`. In Python, import `doc_grounded_rag`; the
stage packages (`ingest`, `chunking`, `embed`, `index`, `retrieve`, `rerank`,
`generate`, `eval`) and `doc_grounded_rag.pipeline` are documented under
[docs/](docs/). The package is typed (`py.typed`). The lab UI, benchmark
fixtures and development scripts need a repository checkout (below).

## Quick Start

For a complete local demonstration, follow the [demo guide](docs/demo-guide.md).
The [operations runbook](docs/operations-runbook.md) covers readiness, release
checks, and incident diagnosis. See the [engineering case study](docs/architecture-case-study.md)
and [limitations and roadmap](docs/limitations-and-roadmap.md) for measured outcomes.

On a policy document it had never seen, v0.2.0 published no false answers but
gave a usable answer to only 9 of 26 answerable questions
([results](docs/benchmarks/s7-doi-telework/results.md)). The answer stage in
v0.3.0 gives more usable answers on development questions, but
[some false answers remain](docs/benchmarks/answer-stage/README.md#wrong-subject-answers)
and it has not been measured on a fresh document. Check the cited page before
relying on an answer.

### Sprint 4 grounded answers

Start a local llama.cpp server with the
[recommended 4B model](docs/grounded-generation-and-citations.md#run-the-answer-pipeline)
and the alias `rag-local`. The answer command retrieves from the existing index,
has the model point at the sentences that answer the question, publishes those
exact sentences with their citations, and writes one JSON record per question.

```sh
llama-server -m path/to/model.gguf --alias rag-local --host 127.0.0.1 --port 8080 -c 4096
```

In a second terminal, from the repository root:

```sh
uv run --locked --extra dev python scripts/dev.py lab-index
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.answer_pipeline --index data/eval/benefits.sqlite --collection benefits-v1 --query "What is the minimum weekly schedule for employee medical eligibility?"
```

Replace `--query "..."` with `--batch questions.txt` for a UTF-8 file containing
one question per line. In the playground, choose **Generate answer** and click
a citation to read the exact packed passage. [Generation setup, output and limits](docs/grounded-generation-and-citations.md#run-the-answer-pipeline)

### Local playground

The local [Headless UI](https://headlessui.com/react/tabs) playground supports
single-query retrieval, four-mode comparisons, evidence inspection, the
28-question label review, and saved manual assessments. It uses the existing
Python pipeline and cached models. Node.js 24.21.0 (see `.node-version`) is
required to build the UI, in addition to the Python setup below.

Choose **Upload PDF** to index your own document, compare retrieval methods
and check a generated answer against the original page. [PDF walkthrough](docs/lab.md#try-your-own-pdf)

```sh
uv run --locked --extra dev python scripts/dev.py lab-build
uv run --locked --extra dev python scripts/dev.py lab-index
uv run --locked --extra dev python scripts/dev.py lab
```

Open http://127.0.0.1:8765. If weights are missing, first run
`uv run --locked --extra dev dgrag-ops prefetch`.
Label review also works without an index or model weights. Local runs and
reviews are stored in ignored `data/lab/`; use the UI export buttons to share.
See [setup, manual testing, and the recurring sprint checkpoint](docs/lab.md).

### Windows, Linux, and macOS

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git.
Clone this repository into any directory, then run these commands from its root
in PowerShell, bash, or zsh:

```sh
uv sync --locked --extra dev
uv run --locked --extra dev python scripts/dev.py setup
uv run --locked --extra dev python scripts/dev.py check
uv run --locked --extra dev python scripts/dev.py noop
uv run --locked --extra dev python scripts/dev.py smoke
```

uv downloads Python 3.12.13 when needed and recreates .venv using uv.lock.
Setup creates .env from .env.example only when missing. No activation, make, or
PowerShell is required. After moving a checkout or changing OS, recreate .venv
instead of copying it. The setup describes the same Python/dependency versions;
native binaries and system tooling still depend on the host OS and architecture.

The smoke command parses the sample PDF and indexes it twice, enforcing zero
writes on the second pass. It explicitly injects hash embeddings to validate
pipeline wiring without model downloads. Outputs live under ignored data/smoke/.
It also queries that index through normalization, dense retrieval, BM25, fusion,
and a no-op reranker, checking that the CLI returns evidence successfully.
Normal indexing uses the real SentenceTransformer provider and requires cached
weights; see [the local retrieval stack](docs/decisions/0002-local-retrieval-stack.md)
for the pinned model revisions and [indexing setup](docs/embeddings-and-indexing.md)
for the prefetch workflow. Model-dependent integration tests are opt-in.

After prefetching, `uv run --locked --extra dev python scripts/dev.py models`
runs the real-model integration tests offline on any supported development OS.

[Development checks](.github/workflows/check.yml) run this same setup and
validation on Windows, Linux, and macOS for PRs to main, merge queues and manual
dispatch. Development pushes use focused Ubuntu feedback. The main push
checks for an already validated PR tree before scheduling the matrix.

### Agent skills and MCPs

[AGENTS.md](AGENTS.md) is the agent entry point. All seven skills are bundled under
[.agents/skills](.agents/skills), including their helpers, templates, and licenses.
Open the repository itself in Codex so it discovers the project skills.
[Skill provenance](.agents/skills/SOURCES.md) describes the bundled copies.
The lab dashboard uses the pinned [Impeccable](.agents/skills/impeccable/SKILL.md)
design skill; `PRODUCT.md` and `DESIGN.md` carry its project context.

[.codex/config.toml](.codex/config.toml) defines Context7 and Hugging Face.
Codex loads project MCP configuration for trusted projects; open/trust the folder
in the client and inspect its MCP settings. On each new machine, authorize the
accounts if needed through the UI or with the standalone Codex CLI:

```sh
codex mcp list
codex mcp login context7
codex mcp login huggingface
```

If the IDE provides Codex but the terminal cannot find codex, use the IDE's MCP
settings or [install the standalone CLI](https://developers.openai.com/codex/cli/).
A Context7 OAuth redirect mismatch can be retried with
`codex mcp login context7 --oauth-client-registration dcr`.
GitHub uses the user's connected plugin; reconnect it in the new client if
needed. GitHub CLI workflows additionally need gh and gh auth login.

Credentials, private documents, model caches, .env, and .venv are machine-local.
The repository carries their configuration, not their contents. Commit the
setup files, uv.lock, .python-version, AGENTS.md, .agents/, and .codex/config.toml
to make this setup available in future clones.

Repository discovery and MCP scope follow the official
[skills](https://learn.chatgpt.com/docs/build-skills) and
[MCP](https://learn.chatgpt.com/docs/extend/mcp) documentation. Dependency locking
uses [uv's cross-platform lockfile](https://docs.astral.sh/uv/guides/projects/).

### Existing make workflow (POSIX shell)

The original Makefile is also available with Python 3.11/3.12, pip, and make.
Use the uv commands above for the pinned environment and portable setup.

## Configuration

Copy the example environment file when you start working with real local data:

```sh
test -f .env || cp .env.example .env
```

Then set at least:

```sh
DOCS_DIR=data/pdfs
PROFILE=dev
CHUNK_SIZE=512
CHUNK_OVERLAP=64
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
RERANKER_MODEL=cross-encoder/ms-marco-MiniLM-L6-v2
RERANKER_MODEL_REVISION=c5ee24cb16019beea0893ab7796b1df96625c6b8
RERANKER_MAX_SEQUENCE_LENGTH=512
RERANKER_FALLBACK_ON_UNAVAILABLE=true
DENSE_TOP_K=20
KEYWORD_TOP_K=20
FUSION_RRF_K=60
RERANK_CANDIDATE_COUNT=20
FINAL_RESULT_COUNT=5
RERANKER_BATCH_SIZE=16
LOG_LEVEL=INFO
```

The no-op pipeline does not require real PDFs or a populated `.env` file.

## Commands

Query an existing index with cached semantic model weights:

```sh
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.retrieve_rerank_pipeline --query "Who is eligible for benefits?" --index data/index/vector_store.sqlite --collection default
```

The command returns one JSON evidence response on stdout and stage logs on
stderr. An empty result is successful. Missing reranker weights produce an
explicit fallback status; use `--strict-rerank` to fail instead. The dense model
must match the index. See [query options and model setup](docs/retrieval-and-reranking.md)
for filters, budgets, error stages, and prefetch instructions. The POSIX make
equivalent is `make query QUERY='Who is eligible for benefits?'`.

```sh
make install
```

Install the package in editable mode with development dependencies.

```sh
make format
```

Format Python files and sort imports with Ruff.

```sh
make lint
```

Run Ruff linting and formatting checks without modifying files.

```sh
make typecheck
```

Run strict mypy checks over `src/` and `tests/`.

```sh
make test
```

Run the pytest suite.

```sh
make coverage
```

Run tests with coverage and enforce the current minimum threshold.

```sh
make check
```

Run the local quality gate: lint, typecheck, tests, and coverage.

```sh
make run-noop
```

Run the Sprint 0 no-op pipeline from mock input to mock cited answer.

```sh
make ingest INPUT=data/pdfs OUTPUT=data/processed/chunks/chunks.jsonl MODE=overwrite
```

Run the Sprint 1 PDF ingestion pipeline and write chunk artifacts.

```sh
make embed-index CHUNKS=data/processed/chunks/chunks.jsonl INDEX=data/index/vector_store.sqlite COLLECTION=default
```

Run the Sprint 2 embed+index pipeline from chunk artifacts into the local vector
index.

```sh
make ingest INPUT=tests/fixtures/pdfs/sample_policy.pdf OUTPUT=/private/tmp/doc-grounded-rag-s2-docs-chunks.jsonl MODE=overwrite
make embed-index CHUNKS=/private/tmp/doc-grounded-rag-s2-docs-chunks.jsonl INDEX=/private/tmp/doc-grounded-rag-s2-docs-vector.sqlite COLLECTION=sprint2_docs
make embed-index CHUNKS=/private/tmp/doc-grounded-rag-s2-docs-chunks.jsonl INDEX=/private/tmp/doc-grounded-rag-s2-docs-vector.sqlite COLLECTION=sprint2_docs
PYTHONPATH=src pytest tests/test_index_reader.py -q
```

Run a verified Sprint 2 local build, reindex, and query-smoke workflow. The
second `make embed-index` run should report unchanged rows and zero writes.

```sh
make clean
```

Remove local tool caches.

## Coding Standards

- Use the `src/` package layout and import the package as `doc_grounded_rag`.
- Keep shared data contracts in `src/doc_grounded_rag/contracts`.
- Preserve citation metadata through pipeline handoffs.
- Keep stages independent: ingest, index, retrieve, rerank, generate, eval, and
  pipeline should communicate through typed contracts.
- Use dependency injection for components that touch files, models, databases,
  or indexes.
- Prefer explicit, typed Python compatible with strict mypy.
- Log pipeline stage start, finish, duration, and failures with stage context.
- Do not generate answers from unsupported context.

## PR Checklist

Before merging, confirm:

- Contract changes preserve required traceability fields such as `doc_id`,
  `source_file`, `page`, `chunk_id`, and `chunk_index`.
- New or changed behavior has focused tests.
- Pipeline-facing code logs stage transitions and raises clear stage-aware
  errors.
- `make check` passes locally.
- `make run-noop` still runs from mock input to mock cited answer when pipeline
  wiring changes.

## Evaluation

Sprint 5 uses a versioned dataset pin to replay the reviewed inputs. See the
[evaluation input contract and development run](docs/evaluation-and-error-analysis.md).

The unified benchmark runs four retrieval methods and scores grounded answers.
With the local benefits index and generation server ready, run:

```sh
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.evaluation_pipeline run --manifest tests/fixtures/evaluation/benefits_v1/manifest.json --dataset-pin configs/evaluation/benefits-v1.pin.json --index data/eval/benefits.sqlite --collection benefits-v1 --model-file MODEL.gguf --runtime-version b12857-2f94007cc
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.evaluation_pipeline compare --baseline configs/evaluation/benefits-qwen-dev-quality.baseline.json --candidate eval/runs/RUN_ID/baseline.json
```

Use the printed run ID in the second command. Open `report.md` in that run
directory or choose **Evaluations** in the lab for question-level findings.

The versioned retrieval fixture contains 28 source-labeled questions over 14
synthetic employee-benefits pages, with fixed development/test splits. Labels
include exact evidence excerpts and explicit no-answer cases. All 28 decisions
are recorded in the [review worksheet](docs/benchmarks/s3-label-review.csv).
Validate the schema, chunk references, and fingerprints without models:

```sh
uv run --locked --extra dev python -m doc_grounded_rag.eval.dataset --manifest tests/fixtures/evaluation/benefits_v1/manifest.json
```

Compare dense, keyword, hybrid, and hybrid-plus-rerank retrieval against a matching
index with cached model weights:

```sh
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.evaluate_retrieval --manifest tests/fixtures/evaluation/benefits_v1/manifest.json --index data/eval/benefits.sqlite --collection benefits-v1 --output data/eval/benefits-dev-v1.json
```

The report includes Precision@k, Recall@k, MRR, nDCG@k, latency percentiles, raw
results, failures, and model/configuration fingerprints. It defaults to the
development split and refuses to overwrite reports. See [dataset setup, metric
conventions, and reproducibility](docs/retrieval-evaluation.md). The Sprint 3
FMLA profile passed held-out ranking, candidate recall, latency and failure gates.
Use `configs/retrieval/fmla-shared-first-96.env` to reproduce it.
See [Sprint 3 results and sign-off](docs/sprint3-validation.md).
Answer correctness, faithfulness, and citation evaluation remain planned; the
no-op evaluator does not measure quality.
