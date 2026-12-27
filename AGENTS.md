# Agent handoff: doc-grounded-rag

## Before editing

1. Treat the directory containing this file and pyproject.toml as the repository
   root, regardless of its name, absolute path, operating system, or user.
2. Read README.md, docs/architecture.md, docs/decisions/0001-system-boundaries.md,
   docs/decisions/0002-local-retrieval-stack.md, and the relevant board in
   docs/sprints/. Boards are plans, not proof of code
   completion.
3. Inspect git status and the relevant diff; preserve existing local changes.
4. Read the applicable repository skill under .agents/skills/ (see below).
5. Use the pinned environment and verify MCP availability when needed. Do not
   assume that a previous laptop's authentication exists on this one.

Explicit user instructions take precedence over this handoff. This file does not
authorize publishing, deployment, or changes to external data.

## Portable development environment

Prerequisites: Git and uv on PATH. Follow the uv installation link in README.md
if needed. Codex and GitHub CLI are optional development tools, not RAG runtime
dependencies.

From the repository root, the same commands work in PowerShell, bash, and zsh:

```sh
uv sync --locked --extra dev
uv run --locked --extra dev python scripts/dev.py setup
uv run --locked --extra dev python scripts/dev.py check
uv run --locked --extra dev python scripts/dev.py noop
uv run --locked --extra dev python scripts/dev.py smoke
```

- .python-version pins Python 3.12.13; uv.lock pins resolved dependencies across
  supported platforms. Recreate .venv on each machine or after moving a checkout.
  Never copy a virtual environment between paths or operating systems.
- setup creates .env from .env.example only when absent and creates data/pdfs.
  Preserve local overrides. Private PDFs, indexes, and generated smoke output
  belong under ignored data/.
- scripts/dev.py resolves paths from its own location and uses the active Python
  interpreter. No activation, make, PowerShell, or absolute local path is required.
- Use uv run --locked --extra dev python -m pytest <test-path> for focused tests.
  check runs Ruff, strict mypy, pytest, and the coverage gate. Use noop for wiring
  changes and smoke for ingestion/index changes; smoke verifies zero writes on
  the second indexing pass.
- After prefetching pinned weights, `scripts/dev.py models` opts into both real
  model integration tests, without OS-specific shell syntax. They block network
  access, so load models through `model_cache.cached_model_path`, not by name.
- Update uv.lock only for intentional dependency changes. Preserve .gitattributes:
  PDF line-ending conversion changes fixture bytes, offsets, and document hashes.
- If host sandbox permissions block uv caches or test temporary directories,
  follow the host's escalation mechanism instead of weakening checks.

## Repository skills

Read .agents/skills/<name>/SKILL.md for the applicable task. These copies,
including helpers, references, templates, and upstream licenses, travel with the
repository; user-home installations are not required.

| Skill | Use |
| --- | --- |
| rag-development | Pipeline implementation and debugging |
| rag-evaluation | Benchmarks, ranking metrics, citations, and abstentions |
| impeccable | Owner-requested dashboard/UI design, critique, and verification |
| pdf | PDF content and layout review |
| jupyter-notebook | Experiment notebooks |
| gh-fix-ci | Failing GitHub Actions PR checks; needs gh and its own authentication |
| security-best-practices | Requested security review or secure coding work |
| deslop | Requested cleanup of AI-generated slop in a branch diff, behavior unchanged |
| thermo-nuclear-code-quality-review | Explicitly requested strict maintainability review of a branch; user-invoked only |
| migrate-oxlint-config | Owner-requested adoption of @cloudflare/oxlint-config in lab/ (no linter today) |

Open Codex inside this repository so it can discover .agents/skills. If the host
does not support automatic skill discovery, read the relevant files explicitly.
Prefer these repository copies if user-scoped skills with the same names also
exist. Optional helper tools such as gh, notebook kernels, or PDF renderers are
installed only when that workflow needs them; they are not all RAG dependencies.

## MCP setup on each machine

.codex/config.toml contains project-scoped endpoints for context7 and huggingface.
It contains no credentials, machine paths, trust overrides, or model preferences.
Open/trust this repository through the local Codex client so project settings
load. If a client does not read Codex project settings, configure the same
endpoints in that client's supported MCP settings.

| Server | Endpoint | Use |
| --- | --- | --- |
| context7 | https://mcp.context7.com/mcp | Current dependency documentation |
| huggingface | https://huggingface.co/mcp | Model/dataset/documentation research |

Check available tools or run codex mcp list from this repository. Authenticate
only when required, via the client's MCP settings or:

```sh
codex mcp login context7
codex mcp login huggingface
```

If Context7 login reports a redirect mismatch, retry with
codex mcp login context7 --oauth-client-registration dcr. If codex is not on
PATH, use the installed client's MCP settings or install the standalone CLI;
do not embed an IDE extension version or local executable path in this repo.
Reload the client if tools do not appear after configuration.

GitHub was provided through an account-connected plugin on the original machine,
not a third server in this config. Verify the GitHub connector on the current
host; reconnect if required. gh auth login is an alternative for CLI workflows,
but its authentication is separate from the connector and Git credentials.

OAuth sign-ins and private data do not travel in Git. Never copy credentials into
this repository or assume an authenticated MCP is available on another device.
These tools assist development; the application remains local-model based.

## Baseline and remaining work

Verified dev Windows baseline on 2026-10-13:
454 tests passed, two cached-model integration tests skipped, and 93.03%
application coverage; lint, formatting, types, noop, and the extended
indexing/retrieval smoke passed. Both real-model integration tests separately
passed offline through `scripts/dev.py models`. The documented real-PDF ingestion,
semantic index/reindex, and strict reranked query workflow also passed, with zero
writes on the second indexing pass and correct claims evidence on page 1.
Before integration onto dev, a fresh copy in a
differently named directory containing spaces recreated its own environment and
passed setup, noop, smoke, and bundled notebook scaffolding. Setup preserves an
existing .env.
GitHub Actions run 38401339818 passed the Windows, macOS, and Ubuntu jobs for
implementation commit 9df10cb. Those jobs run check, noop, and smoke; real-model
integration and semantic measurements above were verified locally on Windows.
Report the commands, commit, and platform actually tested.

The dev branch additionally implements a cached local SentenceTransformer
embedding provider, query normalization, metadata filters, and BM25 keyword
retrieval with scoring diagnostics. The retrieval contracts include queries,
candidates, and query-aware reranking. Issue #38 adds RRF fusion, candidate
budgeting, and channel rank provenance. Issue #39 adds local cross-encoder
reranking, model/truncation/timing diagnostics, and explicit unavailable-model
fallback (`retrieval_candidate.v4`). See the live
issue mapping in docs/sprints/SPRINT_3_EXECUTION_BOARD.md; its original ticket
numbers differ from GitHub. Issue #40 adds the retrieval service and CLI
(`python -m doc_grounded_rag.pipeline.retrieve_rerank_pipeline --query "..."`), reading a
single read-only SQLite snapshot for both channels. Its `retrieval_result.v1`
envelope contains the typed query and evidence candidates for Sprint 4. The
portable smoke now exercises this CLI with explicit test doubles. Issue #41 adds
a strict evaluation dataset validator, 28 source-labeled questions over 14
synthetic employee-benefits pages, and a reproducible fixture builder. Labels
are assistant-authored independently of retrieval and were accepted in source review;
the fixed split contains 16 development and 12 test queries. See
docs/retrieval-evaluation.md. Issue #42 adds the comparison CLI
(`python -m doc_grounded_rag.pipeline.evaluate_retrieval`), Precision@k, Recall@k, MRR,
nDCG@k, latency percentiles, paired dense-baseline deltas, and versioned reports.
It defaults to the development split, shares one immutable index snapshot across
four modes, and forces strict reranking. Failed queries stay in reports;
answerable failures contribute zero to aggregate ranking means. No-answer cases
are counted separately. Issue #39 real-model verification and #44 regression/
documentation work are now complete. The reproducible #43 tuning grid selected
dense=10, keyword=5, RRF=60, rerank=10, final=5 on development data. Its measured
profile and results are committed as review artifacts, but not promoted: held-out
MRR decreased from 0.939394 (hybrid) to 0.931818 (reranked), and nDCG also fell.
The application defaults remain 20/20/60/20/5. Do not silently switch to the
candidate or tune against the exposed held-out set. The later FMLA shared-first
profile passed the fresh held-out gate for #43. See the Sprint 3 sign-off below.
The owner explicitly chose to retain this Sprint 3 quality gate on 2026-10-13.
docs/benchmarks/s3-label-review.csv records all 28 accepted v1 decisions.
The seven FMLA development reviews recorded two acceptances and five change requests.
The revised FMLA corpus, opt-in reranker wording and development replay are documented
in docs/sprint3-validation.md. The revised lab uses port 8768 and separate review storage.
See docs/lab.md for setup. docs/sprint3-validation.md defines the review procedure
and next experiment protocol. Do not mark worksheet export as human review or
reuse v1 test queries as fresh held-out data.
See docs/sprint3-validation.md, scripts/tune_retrieval.py, and
docs/benchmarks/s3-tuning-windows-x86_64.json for reproduction, measurements,
regression analysis, and the failed promotion gate. Hash/fake-scorer tests still
prove wiring only. Model caches remain machine-local. Check GitHub for issue state.
Confirm current code before relying on this snapshot.

Normal indexing requires the pinned cached model weights. HashEmbeddingProvider
is used explicitly by the portable smoke command, not by default production
indexing. Model-dependent integration tests are opt-in; a skipped model test is
not evidence of semantic quality. Preserve typed stage boundaries,
citation metadata, idempotent writes, and meaningful insufficient-evidence
behavior. Current v1 is a single-domain text-PDF CLI with local models; OCR,
production web UI, streaming, and multi-turn conversation require an explicit
scope change. On 2026-10-13 the owner explicitly added a local development
playground using Headless UI and an incremental UI/manual-assessment checkpoint
at the end of every sprint from Sprint 3 onward.

## Local playground and sprint assessment

Sprint 4 is complete on `dev`. See the [Sprint 4 sign-off](docs/sprints/SPRINT_4_EXECUTION_BOARD.md#sign-off-evidence)
for the owner-authorized agent assessment and exact run IDs. The strict answer
CLI and lab use a loopback llama.cpp server for model-specific tokenization and
generation. Follow [the generation setup](docs/grounded-generation-and-citations.md#run-the-answer-pipeline)
on a new host. Model files and machine-local run artifacts stay under ignored
storage.

Sprint 5 is complete on `dev`. Use the pinned development benchmark and the
lab's **Evaluations** tab to compare changes. The sign-off records the two
matching live runs and the authorized agent assessment. The subsequent
development replay records the fixes for #47–49.
[Sprint 5 sign-off](docs/benchmarks/s5-benefits-dev/README.md) and
[quality follow-ups](docs/benchmarks/s5-quality-followups/README.md).

Sprint 6 adds `scripts/dev.py health`, `demo` and `release`. Use the
[operations runbook](docs/operations-runbook.md) and the [clean-checkout
demo and agent assessment](docs/benchmarks/s6-release/README.md) when
validating changes to readiness, reliability or the release gates.

The post-Sprint-6 lab work (PDF upload, redesigned bench, upload chunking)
was closed out on 2026-12-05 with an owner-authorized agent assessment; see
the [close-out record](docs/benchmarks/post-s6-lab/README.md) and issues #53–59.

The owner closed the project at v0.1.0 on 2026-12-07; see
[CHANGELOG.md](CHANGELOG.md) and the [release check](docs/benchmarks/v0.1.0-release/README.md).
v0.2.0 (MIT) renamed the import package from `rag` to `doc_grounded_rag`
and added package metadata and `dgrag-*` console commands. Historical
records under docs/benchmarks/ and docs/sprints/ keep the old `rag` names
for what ran at the time. Releases ship the wheel as a GitHub release asset;
the owner chose not to publish to PyPI.
v0.3.0 (2026-12-27) closes the Sprint 7, answer-stage and one-command setup
work. The owner scoped v0.4.0 as API model providers (OpenAI and Claude first),
an Ask page that also sets up the app, and a Windows desktop app in Rust; see
[the roadmap](docs/limitations-and-roadmap.md#planned-for-v040).
Sprint 7 (generalization on a new public-domain document) is complete on
`dev` as of 2026-12-26; see the
[sign-off](docs/sprints/SPRINT_7_EXECUTION_BOARD.md#sign-off-evidence). One exit
criterion was not met: stripping upload headers (#53) regressed retrieval and
was not merged. The owner accepted all 33 questions and they are frozen by
`configs/evaluation/doi-telework-v1.pin.json`. The single run is recorded in
[results](docs/benchmarks/s7-doi-telework/results.md); the questions are now
exposed and must not be used for tuning or as fresh held-out data. Follow the
[working protocol](docs/generalization-evaluation.md) and the measurement
rules in [the Sprint 7 board](docs/sprints/SPRINT_7_EXECUTION_BOARD.md);
never run, tune against or rerun the question set outside that protocol. The
owner's target user is one person querying their own PDFs on their own
machine (decided 2026-12-26). The unseen document gave no false answers but
only 9 usable answers to 26 answerable questions, so start the next work from
[the roadmap](docs/limitations-and-roadmap.md) and issues #73–79, and measure
fixes on new development questions.

The answer stage was rebuilt on 2026-12-27: the model points at numbered source
sentences and the application publishes them. It needs the 4B model named in
[the generation setup](docs/grounded-generation-and-citations.md#run-the-answer-pipeline).
See the [measurements](docs/benchmarks/answer-stage/README.md), including one
false answer on the check split. An answer that seems to be about another
subject is shown with a warning, not withheld (owner decision, 2026-12-27; #81
stays open). The IRS 526, IRS 503 and FAA AC 107-2A sets are all exposed: use
them for development and do not present any as held-out evidence.

The owner requested Impeccable for the dashboard on 2026-11-22, prioritizing
retrieval-method comparison and evidence inspection. Read
`.agents/skills/impeccable/SKILL.md` for UI work, plus `PRODUCT.md`, `DESIGN.md`,
and the matching `.impeccable/surfaces/` brief. The pinned skill and license
travel with the repo; its engine is downloaded per machine when needed. Keep
runtime captures/caches out of Git. This design tooling is separate from the
RAG runtime and does not require an Impeccable account to operate the lab.

Lab implementation validation on Windows, 2026-10-13: 471 Python tests passed,
two opt-in skips, 92.45% coverage; lint/types/noop passed. Seven Chromium UI
tests, frontend formatting/build, and a live browser query through all four
real-model modes passed. These checks do not constitute human assessment.

- `lab/` contains the React/TypeScript/Headless UI frontend. `.node-version` pins
  Node 24.21.0; `lab/package-lock.json` pins npm dependencies. Recreate
  `node_modules` and `dist` on each machine; neither is committed.
- `uv run --locked --extra dev python scripts/dev.py lab-build` runs npm ci and
  the typed production build. `lab-index` indexes the benefits fixture with
  cached real models. `lab` serves the built UI/API at http://127.0.0.1:8765.
- `uv run --locked python scripts/start.py` is the end-user path: it downloads
  the pinned models and tools, builds the UI and runs the lab with its answer
  model. Keep its pins in step with the generation setup and `.node-version`.
- `src/doc_grounded_rag/lab` adapts existing retrieval and metric services. Keep model and
  ranking logic in their original stages. The HTTP server binds to loopback;
  this is a development tool, not a public application server.
- Local runs, label-review events, and manual assessments are stored under
  ignored `data/lab/`. Reviews never automatically rewrite benchmark labels,
  promote configuration, or close issues. User review must remain distinct from
  agent/browser smoke checks. Never fabricate a human reviewer.
- For UI changes, run `npm run format:check`, `npm run build`, and `npm test`
  from `lab/` (install Chromium once with `npx playwright install chromium`).
  Run the Python check and noop for adapter changes. Browser tests mock API
  responses; verify one actual cached-model browser query separately when
  changing the browser/API boundary.
- Every sprint from Sprint 3 onward must expose its new behavior in the smallest
  useful lab view, define expected manual observations, run automated checks,
  record a human manual assessment, and link unresolved findings to issues
  before sign-off. See docs/lab.md for the workflow and future sprint scope.
- For Sprint 3 the owner accepted the agent-run lab check and waived a separate
  human assessment. The selected FMLA profile and final held-out results are in
  `docs/benchmarks/s3-reference-host/agreement.md`. Continue with
  `docs/sprints/SPRINT_4_EXECUTION_BOARD.md` for grounded answer generation.
