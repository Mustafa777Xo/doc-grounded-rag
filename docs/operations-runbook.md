# Local operations and release criteria

## Sprint 6 acceptance criteria (v1)

Use the pinned benefits development split and the saved Sprint 5 quality
baseline. A release must finish all 16 queries with zero operational failures,
zero answers to the two out-of-scope questions, and no regression reported by
the baseline comparison. Clarification is a valid user-visible outcome.
The deterministic CI evaluation checks wiring and catches deliberately degraded
scores. The local demo checks actual model behavior.

| Signal | Objective | Where to inspect it |
| --- | --- | --- |
| Dependency readiness | All five components ready before a strict demo | `scripts/dev.py health` or the lab's System health dialog |
| Retrieval and generation | 16/16 completed, zero pipeline errors, published citation coverage and sentence support both 1.0 on the fixed fixture | `report.json`, `answers.json`, `demo.json` |
| Per-query time | Investigate p50 above 20 s or p95 above 40 s on the Windows i7-1355U, 15.7 GiB reference machine | `query_p50_ms` and `query_p95_ms` sum the selected retrieval and answer times by query |
| Full evaluation wall time | Reference-host planning budgets of p50 ≤ 6 minutes and p95 ≤ 12 minutes across repeated demos; default hard limit 15 minutes per demo | `duration_ms` in each `demo.json`. Use the same model, runtime and workload when comparing |
| Traceability | Every emitted evaluation retrieval event and answer record can be joined to the published run directory by its run ID | JSON logs on stderr and `answers.json` |

The Sprint 5 replay on this host measured query p50 10.48 s and p95 13.10 s.
Performance budgets provide investigation thresholds; shared CI runners use
behavioral gates. Measure latency again on a different host and record CPU,
RAM, model, context, and cold/warm state. Retain several full demo runs before
interpreting an evaluation p95. Quantiles use linear interpolation.

## Readiness and failure handling

`uv run --locked --extra dev python scripts/dev.py health` prints one
`readiness.v1` JSON record. Exit 0 means ready and exit 1 means degraded or
failed. `GET /api/health` uses the same schema with HTTP 200 or 503. Set
`--index`, `--collection`, `--storage` and `--port` to inspect another setup.

| Component | What is checked | Recovery |
| --- | --- | --- |
| Index | Read-only SQLite snapshot, nonempty collection, matching embedding revision and dimension | Select the correct collection or rebuild it with `lab-index` |
| Embedding and reranker | Tokenizer, config and weight files at the pinned local revisions | Run the model prefetch command in the demo guide |
| Generator | Local server responds and advertises the configured model alias | Start llama.cpp and check the port and alias |
| Storage | A temporary file can be created, written and removed in the run directory | Select a writable directory and check free space |

The development profile can use fused retrieval when the reranker is
unavailable and fallback is enabled. Its response and log include the reason.
The demo profile enforces strict reranking. The test profile supports explicit
test doubles; selecting it alone never replaces a production model.

Embedding batches, dense search, keyword search, index reads and reranking
have bounded waits (180 s by default). A timed-out native call can finish in
its daemon thread. It holds its one stage slot until it returns. New work
cannot accumulate behind a stalled model, and a failed embedding batch
cannot reach the writer. Restart the local process if a lane remains busy.
Lightweight in-process stages check elapsed time at completion. Local chat
defaults to a 180 s socket timeout with a maximum of two attempts on transient
transport failures and bounded exponential backoff. Permanent provider errors
and invalid replies surface immediately. The demo's separate process limit
covers the whole evaluation, including preflight and model startup.

## Diagnose a run

Start with the exit code, then the error stage and run ID. Search the JSON
logs for that run ID, then its query ID. Retrieval events include stage time,
candidate counts and errors. Answer completion events include outcome, profile
and duration. Ingest and index summaries expose the ID used in their stage
logs. Abstentions carry no claims or citations. Provider errors stay visible
as generation failures. For a model-quality incident, compare the two
baselines, inspect the first affected query's quotes and raw replies, and keep
both run directories.

## Release and CI

Install the Node version in `.node-version` and Chromium as described in the
demo guide. Run `uv run --locked --extra dev python scripts/dev.py release`.
It runs the static checks, Python behavioral suite including the pinned CI
evaluation, then frontend formatting, production build and browser tests.

| Regression | Gate |
| --- | --- |
| Index CLI rewrites unchanged source chunks | Second public CLI invocation must report zero writes |
| Outage is reported as insufficient evidence, or citations refer to the wrong passage | Answer pipeline and quality evaluation fixtures |
| A blocked native model accumulates background calls | Stage deadline and occupied-lane test |
| An unavailable generator hides healthy retrieval or remains stale after recovery | Component probes and the browser's degraded-to-ready scenario |
| A candidate drops a required quality metric | Pinned comparison fails and names the metric |

Python pushes to `dev` run static checks and changed-area behavioral tests on
Ubuntu, falling back to the Python suite for shared or unfamiliar paths.
Pull requests to `main`, merge queues and manual dispatch run the full matrix.
On a push to `main`, CI skips the expensive jobs only when it can associate
the exact merge with a successful PR run whose browser job tested the same
Git tree. Direct pushes, unavailable proof and different trees run the matrix.
The lightweight routing job records the decision in Actions.
