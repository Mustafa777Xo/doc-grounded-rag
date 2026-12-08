# v0.1.0 release check

On 2026-12-07 the owner closed the project at v0.1.0 and deferred Sprint 7.
These checks ran before the release commit, on `dev` at `a3dd7f6` with only
documentation changes in the working tree. The release commit afterwards
added an sdist exclusion to `pyproject.toml`; it changes packaging only.

Host: Windows 11, Intel Core i7-1355U, 15.7 GiB RAM (the Sprint 6 reference
laptop). Runtime: llama.cpp `b12857-2f94007cc` serving the pinned
Qwen2.5-1.5B-Instruct Q4_K_M GGUF as `rag-local` on loopback port 8080.

## Release gate

`uv run --locked --extra dev python scripts/dev.py release` exited 0:

- Ruff, strict mypy and pytest: 593 passed, two opt-in model tests skipped,
  89.93% coverage (gate 60%).
- Lab: Prettier format check, typed production build and 13 of 13 Chromium
  tests.

`scripts/dev.py health` reported all five components ready (index
`benefits-v1` with 14 chunks, cached embedding and reranker, generator,
storage).

## Benchmark replay

`scripts/dev.py demo` run `61f8aac615bf4be793bf11caead23a8e` passed with no
regressions against the [Sprint 5 baseline](../../../configs/evaluation/benefits-qwen-dev-quality.baseline.json).
The full record is in [demo.json](demo.json).

| Measure | v0.1.0 | Sprint 6 (`deee96a`) |
| --- | --- | --- |
| Questions | 16 | 16 |
| Ordinary answers / false abstentions | 12 / 0 | 12 / 0 |
| Clarifications on ambiguous questions | 2 of 2 | 2 of 2 |
| Correct out-of-scope abstentions | 2 | 2 |
| Pipeline errors | 0 | 0 |
| Faithfulness / citation coverage | 1.0 / 1.0 | 1.0 / 1.0 |
| MRR / Recall@5 / nDCG@5 | 1.0 / 0.982 / 0.988 | 1.0 / 0.982 / 0.988 |
| Query time p50 / p95 | 7.57 s / 9.54 s | 9.73 s / 12.34 s |
| Total run | 207.7 s | 178.45 s |

The first query included about 85 s of cold embedding-model loading, which
explains the longer total despite faster per-query times. Timings are from
one run on one machine.

These are known development questions. They show that v0.1.0 has not
regressed; they are not evidence of quality on unseen documents.

## Packaging

`uv build` produced `doc_grounded_rag-0.1.0-py3-none-any.whl` (the `rag`
package, 81 files) and a source archive. Hatch reads `.gitignore` but not
`.git/info/exclude`, so the first source archive contained a machine-local
`.claude/settings.local.json`. The release commit excludes `.claude` from
the sdist; the rebuilt archive has no `.claude` entries.

The wheel installs the pipeline modules only. The lab frontend, fixtures,
model weights, the llama.cpp runtime and indexes come from a checkout and the
[demo guide](../../demo-guide.md).

## Not done

- No human manual assessment was recorded for this release; the checks above
  are automated.
- Sprint 7 did not run. See the [board](../../sprints/SPRINT_7_EXECUTION_BOARD.md).
