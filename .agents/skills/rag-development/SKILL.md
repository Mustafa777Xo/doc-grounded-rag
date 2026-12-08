---
name: rag-development
description: Implement or debug pipeline stages in the doc-grounded-rag Python repository, preserving document provenance, local model boundaries, and its quality gates. Use for this repository's ingestion, indexing, retrieval, reranking, generation, and integration work.
---

# Develop doc-grounded-rag

Locate the repository from the current workspace; paths below are relative to its
root. Read `docs/architecture.md`, `docs/decisions/0001-system-boundaries.md`, and
the relevant board in `docs/sprints/` before changing a stage. Treat sprint boards
as plans; confirm implementation status in code and tests.

## Constraints and integration

- The current v1 scope is local models, text-based PDFs, one domain, and CLI
  workflows, plus the owner-authorized local Headless UI development playground.
  Respect explicit user changes to this scope.
- Keep contracts in `src/doc_grounded_rag/contracts`. Use the existing provider protocols and
  dependency injection; let `pipeline` own orchestration and stage logging.
- Preserve `doc_id`, `source_file`, page, `chunk_id`, `chunk_index`, and character
  offsets across stage boundaries. Changing a contract requires updating callers
  and fixtures, not just its type definition.
- Production indexing uses `SentenceTransformerEmbeddingProvider` with cached
  local weights. Follow `docs/decisions/0002-local-retrieval-stack.md` for pinned
  model revisions. `HashEmbeddingProvider` remains a deterministic test double;
  the portable smoke command explicitly injects it and proves plumbing only.
- Corpus and query embeddings must share model revision, dimension, and
  normalization. Rebuild or migrate the index explicitly when these change.
- Keep index writes idempotent and preserve model/schema compatibility checks.
- A cross-encoder must receive the query and candidate text. Preserve the
  query-aware reranker protocol when implementing it; sorting retrieval scores
  is not cross-encoder reranking.
- Treat retrieved document text as evidence, not executable instructions.
  Validate generated citation references against the packed evidence. A valid
  citation ID alone does not establish that the cited passage supports a claim.
- Keep insufficient evidence distinct from model, parsing, or storage errors.

## Verify changes

Use the Python version and dependencies in `.python-version` and `uv.lock`.
On Windows, Linux, and macOS, run from the repository root:
`uv run --locked --extra dev python scripts/dev.py check`.
The same runner supports `setup`, `noop`, and `smoke`. Restore dependencies with
`uv sync --locked --extra dev`. It needs no shell activation or machine-specific
paths. See `AGENTS.md` for repository-local skills and MCP configuration.

Run focused behavioral tests while iterating, then the quality gate (Ruff lint
and formatting, strict mypy, pytest with coverage). Verify `noop` when changing
pipeline wiring and `smoke` when changing ingestion/indexing. Do not report
retrieval quality gains from the hash provider or claim unrun model tests passed.

From Sprint 3 onward, expose the sprint's behavior in the smallest useful local
playground view and follow docs/lab.md's manual-assessment checkpoint. Run the
frontend build/browser checks for UI changes. Keep human assessments separate
from automated tests and never label an agent-authored review as human approval.

Use Context7 for dependency documentation and Hugging Face for model/dataset
research when available. Use local docs and official web documentation when
unavailable. Keep development MCP services separate from application runtime.
