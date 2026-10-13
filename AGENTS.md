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
| pdf | PDF content and layout review |
| jupyter-notebook | Experiment notebooks |
| gh-fix-ci | Failing GitHub Actions PR checks; needs gh and its own authentication |
| security-best-practices | Requested security review or secure coding work |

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

Verified dev Windows baseline on 2026-10-13: 275 tests passed, one cached-model
integration test skipped, and 91.96% application coverage; lint, formatting,
types, noop, and smoke passed. Before integration onto dev, a fresh copy in a
differently named directory containing spaces recreated its own environment and
passed setup, noop, smoke, and bundled notebook scaffolding. Setup preserves an
existing .env.
The workflow in .github/workflows/check.yml checks Windows, macOS, and Linux,
but macOS/Linux execution has not been verified locally. Report the commands
and platform actually tested; a configured CI job is not a passed CI run.

The dev branch additionally implements a cached local SentenceTransformer
embedding provider, query normalization, metadata filters, and BM25 keyword
retrieval with scoring diagnostics. The retrieval contracts include queries,
candidates, and query-aware reranking. Remaining work includes hybrid fusion,
the real cross-encoder adapter, grounded generation, evaluation, and hardening.
Confirm current code before relying on this snapshot.

Normal indexing requires the pinned cached model weights. HashEmbeddingProvider
is used explicitly by the portable smoke command, not by default production
indexing. Model-dependent integration tests are opt-in; a skipped model test is
not evidence of semantic quality. Preserve typed stage boundaries,
citation metadata, idempotent writes, and meaningful insufficient-evidence
behavior. Current v1 is a single-domain text-PDF CLI with local models; OCR,
web UI, streaming, and multi-turn conversation require an explicit scope change.
