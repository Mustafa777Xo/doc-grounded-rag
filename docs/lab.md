# Local development playground

The lab makes Sprint 3 retrieval and manual review accessible in a browser.
It is a local development tool built with React, TypeScript, and
[Headless UI](https://headlessui.com/), not a hosted product. Tabs, forms,
disclosures, review radios, and the evidence dialog use Headless UI primitives.
Its Python adapter calls the existing retrieval service and ranking metrics.

## Start with one command

Install Git and uv, then run this from the repository root:

```sh
uv run --locked python scripts/start.py
```

It adds whatever is missing, starts the answer model and serves the lab at
http://127.0.0.1:8765. Ctrl+C stops both.

| Part | Where it goes | When it is skipped |
| --- | --- | --- |
| `.env` and `data/pdfs` | Repository root | Already there; an existing `.env` is never changed |
| Embedding and reranker models | Hugging Face cache | Pinned revisions are cached |
| Qwen3-4B answer model (2.5 GB) | `data/models/` | The pinned file is there |
| llama.cpp `b12857` | `data/tools/` | Already unpacked |
| Node.js and the UI build | `data/tools/`, `lab/dist` | `lab/dist` is newer than the UI source |
| Sample index | `data/eval/benefits.sqlite` | It matches the embedding model |

Pinned downloads exist for Apple silicon Macs, Linux (x86-64 and ARM) and
Windows (x86-64). On Linux and Windows the answer model runs on the CPU, so
answers take longer than on a Mac. llama.cpp and Node.js archives are checked
against pinned SHA-256 values. An interrupted run continues when you repeat
the command.

| Message | What to do |
| --- | --- |
| Port 8765 is already in use | The app may already be open. Otherwise add `--port 8766` |
| Port 8080 is already in use | Stop that program, or set `GENERATION_PORT` in `.env` |
| The answer model did not start | Read `data/tools/llama-server.log`; the usual cause is too little free memory |

To replace a damaged download, delete its folder under `data/tools/` or
`data/models/` and run the command again.

## Start each part yourself

Install Git, uv, and Node.js 24.21.0 (pinned in `.node-version`, with npm).
From the repository root, in PowerShell, bash, or zsh:

```sh
uv sync --locked --extra dev
uv run --locked --extra dev python scripts/dev.py setup
uv run --locked --extra dev python scripts/dev.py lab-build
uv run --locked --extra dev dgrag-ops prefetch
uv run --locked --extra dev python scripts/dev.py lab-index
uv run --locked --extra dev python scripts/dev.py lab
```

Open http://127.0.0.1:8765. Stop the server with Ctrl+C. To change its port:
`uv run --locked --extra dev python scripts/dev.py lab --port 8766`.
The runner resolves the repository from its own location, so it also works when
invoked from another directory. Paths below are repository-relative.

`lab-build` installs the locked npm dependencies and builds `lab/dist`.
Re-run after UI edits. No Vite development server or external font/CDN is needed
at runtime. `lab-index` uses pinned cached embedding weights and is idempotent;
repeat it to verify zero writes. The default collection is `benefits-v1` in
`data/eval/benefits.sqlite`. Models are loaded offline by the existing adapters.
Prefetch is the explicit network-dependent setup step.

You can open the UI and review labels before building an index. The UI explains
when an index is missing; querying is disabled until it exists. After indexing,
reload. If model weights are missing, a run shows an error for affected modes;
it never silently substitutes hash embeddings or a no-op reranker.

## Sprint 3 manual session

1. In **Playground**, choose a development question and run it. The claims
   question (`benefits-06`) should retrieve the passage stating 45 calendar days
   on displayed page 3. Pages in the UI start at 1; exported metadata starts at 0.
2. Use **Compare all 4** to inspect dense, keyword, hybrid, and hybrid + reranker
   against the same immutable index snapshot. Click a passage to inspect its
   complete text, source, chunk/document IDs, character offsets, channel ranks,
   raw scores, and reranker diagnostics. Escape closes the dialog and returns
   focus. Raw score scales differ and are not confidence probabilities.
3. Change candidate budgets under **Retrieval settings** and run again. Each
   result retains its submitted query, settings, model revisions, dataset and
   index fingerprints, environment, metrics, failures, and elapsed timings.
   These controls do not edit `.env` or application defaults. Interactive timings
   use shared cached models and include the first load; they are not controlled
   p95 latency measurements.
4. Try a custom question and a no-answer fixture such as the gym discount.
   A custom query has no reference metrics; a no-answer query has undefined
   ranking metrics even if nearby passages are returned. Retrieval does not
   generate answers or prove answerability. Known test queries are marked as
   already exposed and must not select the next configuration.
5. Open **Label review**. Read the proposed expectation, full supporting passages,
   excerpts, grades, and the entire source corpus before accepting labels.
   Enter your name, decision, and any source-based corrections. Save the review;
   reload and confirm it remains. Reviewing labels is separate from judging a
   retrieval run. The review count counts decisions, including uncertain or
   changes-requested decisions, not approvals.
6. In **Assessments**, record your manual verdict and observation for the current
   saved run. Include missing evidence, incorrect ranks, UX problems, and next
   actions. A pass here is a human observation, not automatic sprint sign-off.
7. **Download run** exports the exact run JSON. **Export reviews** exports all
   review events and assessments for the current dataset. Share these with the
   developer to reconcile corrections and create/update issues.

The 28 questions cover 14 synthetic employee-benefits text pages, with no
corresponding PDF. The separate `sample_policy.pdf` fixture has different
policy values. To query your own document, see [Try your own PDF](#try-your-own-pdf). The CLI
remains available for ingestion and indexing other corpora. Advanced lab runs
can supply `--manifest`, `--index`, and `--collection` to the server; the index
must exactly match the chosen validated dataset.
Do not load a new held-out dataset into the interactive lab before freezing the
experiment's settings; the lab exposes its questions and reference labels.

## Review the seven FMLA development questions

Open the FMLA lab at http://127.0.0.1:8766 and keep the downloaded PDF open
alongside it. Select a question, open **Label review**, and compare the proposed
answer and cited passages with the PDF viewer's page number. For the fee question,
check whether the guide gives a dollar amount anywhere. Save your decision under
your own reviewer name. The lab records decisions separately from the draft labels.

To reproduce this session on another machine, download the
[DOL employee guide](https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/employeeguide.pdf)
to `data/pdfs/fmla-employee-guide.pdf`. The expected PDF SHA-256 is
`911c8c2635a739e2255daf91fda3f703272b6e20352e39d4153be1a360f1463e`.
After normal lab setup and model prefetch, copy the two files in
`docs/benchmarks/fmla-dev/` into `data/eval/fmla-v1/` (create the directory
if needed). Run from the checkout root:

```sh
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.ingest --input data/pdfs/fmla-employee-guide.pdf --output data/eval/fmla-v1/chunks.jsonl --mode overwrite
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.embed_index_pipeline --chunks data/eval/fmla-v1/chunks.jsonl --index data/eval/fmla-v1/retrieval.sqlite --collection fmla-v1
uv run --locked --extra dev python scripts/dev.py lab --port 8766 --manifest data/eval/fmla-v1/dev-manifest.json --index data/eval/fmla-v1/retrieval.sqlite --collection fmla-v1 --storage data/lab/fmla-dev-v1
```

The manifest contains seven development questions and zero test questions.
The lab accepts this split for source review. Benchmark evaluation and tuning
require both splits. Saved reviews live under `data/lab/fmla-dev-v1` on the
machine where the reviewer entered them.

### Replay the five reported problems

The revised development lab runs on http://127.0.0.1:8768. Select
`fmla-dev-06`, choose **Compare all 4**, and inspect the first and third
reranked passages on PDF page 14. For `fmla-dev-02`, open the page 5
diagram in the inspector and use **Open original PDF** to follow the arrows.
For `fmla-dev-07`, the reference explains that the guide gives no clinic fee.
Reference answers are dataset annotations. The four result columns show actual
retrieval output.

To rebuild this experiment, copy the two files from
`docs/benchmarks/fmla-dev-v2/` to `data/eval/fmla-v2/`. In a new terminal
set the following variables for this session. On PowerShell:

```powershell
$env:CHUNK_SIZE='320'
$env:CHUNK_OVERLAP='0'
$env:CHUNK_HARD_MAX='512'
$env:RERANKER_QUERY_ALIASES='{"pays for":"is responsible for the cost of"}'
```

On bash or zsh:

```sh
export CHUNK_SIZE=320 CHUNK_OVERLAP=0 CHUNK_HARD_MAX=512
export RERANKER_QUERY_ALIASES='{"pays for":"is responsible for the cost of"}'
```

Run from the repository root after lab setup and model prefetch:

```sh
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.ingest --input data/pdfs/fmla-employee-guide.pdf --sentence-boundaries --output data/eval/fmla-v2/chunks.jsonl
uv run --locked --extra dev python -m doc_grounded_rag.pipeline.embed_index_pipeline --chunks data/eval/fmla-v2/chunks.jsonl --index data/eval/fmla-v2/retrieval.sqlite --collection fmla-v2
uv run --locked --extra dev python scripts/dev.py lab --port 8768 --manifest data/eval/fmla-v2/dev-manifest.json --index data/eval/fmla-v2/retrieval.sqlite --collection fmla-v2 --source-pdf data/pdfs/fmla-employee-guide.pdf --storage data/lab/fmla-dev-v2
```

## Comparing evidence in the dashboard

The owner requested the Impeccable dashboard design skill on 2026-11-22 and
prioritized method comparison and evidence inspection. `Compare all 4` is the
primary query action. The shared metrics table aligns each method's scores;
the passage columns show each method's actual ordering. On smaller screens,
the columns stack and the table scrolls horizontally. Use `Browse questions`
to open the question library on a phone.

Focus or hover over a passage to highlight its appearances across methods.
Open `Inspect passage & scores` to see its full text, source metadata, and rank
in each method. `Not in results` means it is absent from that method's returned
list; it does not establish that the source lacks an answer. Failed methods
remain marked as failed. Scores and timing come from the existing API; interactive
timings share a model cache and are not a fair benchmark between methods.

The portable skill is bundled in `.agents/skills/impeccable/`, with its pinned
source recorded in `.agents/skills/SOURCES.md`. `PRODUCT.md`, `DESIGN.md`, and
`.impeccable/surfaces/` preserve product and design context for future agents.
The skill's local engine and captures are development tools; the lab itself
requires no Impeccable account or runtime network assets.

## Persistence and boundaries

`data/lab/runs`, `data/lab/reviews`, and `data/lab/assessments` hold append-only
JSON records. Review events include reviewer, UTC timestamp, query ID, notes,
and dataset fingerprint. New decisions supersede previous decisions in the UI
while preserving history. A persisted sequence preserves save order across
restarts, equal timestamps, and clock adjustments. Older records without a
sequence remain unchanged and sort before new records using their original
timestamp/ID order. Records from a different dataset fingerprint are not
presented as reviews of the current dataset. The UI does not import or overwrite
the committed CSV, alter labels, change defaults, or close GitHub issues.

The server binds only to 127.0.0.1 and serves only the built asset directory.
It validates local Host/Origin headers and requires a JSON request with the lab
header for writes. It serializes requests to avoid competing CPU inference.
Use it on a trusted development machine; it is not a multi-user/public server.
Local artifacts can contain private evidence, so they remain ignored in Git.

## Checks

Backend changes use the normal Python gate and noop:

```sh
uv run --locked --extra dev python scripts/dev.py check
uv run --locked --extra dev python scripts/dev.py noop
```

From `lab/`, install/build and run browser checks:

```sh
npm ci --no-audit --no-fund
npm run format:check
npm run build
npx playwright install chromium
npm test
```

Python tests exercise real local HTTP requests, typed validation, provenance,
failure handling, metric eligibility, immutable labels, and review persistence
with explicit model doubles. Playwright tests cover comparison, dialog keyboard
behavior, missing-index/error states, review reload, export, assessment linkage,
and desktop/mobile layouts with mocked API responses. These do not measure model
quality. Check the actual browser-to-Python-to-model path separately after changes
to that boundary. Browser downloads are test tooling, not runtime requirements.

## Verified implementation checks

On Windows/Python 3.12.13 and Node 24.21.0, 2026-10-13:

- Python gate: 471 passed, two opt-in model tests skipped, 92.45% coverage;
  Ruff, formatting, strict mypy, and noop passed.
- UI: TypeScript/Vite build, formatting, and all seven Chromium browser checks
  passed. Desktop and narrow-layout screenshots were visually inspected.
- Live browser/API/model smoke: all four modes succeeded for `benefits-06` with
  cached real weights. The reranker returned the claims passage first at raw
  page index 2 (displayed page 3), with 45-day evidence and no browser errors.
  Its local run ID is `dc34f35cd48643189dcb116e6d97a79a`; the artifact remains
  under ignored `data/lab/runs/` on the verification machine.

The live smoke is an agent-run integration check, not a human label review,
manual sign-off, or a new benchmark improvement. The new UI CI job is configured
separately from the existing three-platform Python matrix.

The Impeccable dashboard redesign was verified on Windows on 2026-11-22:
474 Python tests passed, two opt-in tests skipped, and 92.45% coverage; lint,
formatting, and strict typing passed. Frontend formatting, TypeScript/Vite build,
and eight Chromium checks passed, including cross-method passage tracing and
automatic clearing of save confirmations. A live cached-model comparison of
`benefits-01` succeeded in all four methods. Desktop (1440 × 900) and phone
(390 × 844) views and their evidence inspectors were visually inspected. The
Impeccable mechanical source scan returned no findings. Independent design
review identified notification overlap; after correction and recapture, the
reviewer scored that fix resolved. These checks are implementation evidence,
not human Sprint 3 assessment or a new retrieval-quality benchmark.

## Required checkpoint at every sprint end

### Sprint 4 playground assessment

Start the local model server and the lab as described in the README. Pick a
retrieval mode, enter a question and click **Generate answer**. The run stores
the answer, its packed context and the retrieval evidence together. Click a
citation to inspect the excerpt and its page-relative span. Escape returns
focus to the citation. Open **Packed context and diagnostics** to inspect
unused passages or the reason for an abstention. Download the run for the
claim-level checks. Record each observation in **Assessments**.

| Scenario on the benefits index | Expected observation |
| --- | --- |
| Ask for the minimum weekly schedule for medical eligibility. | The answer gives the 30-hour minimum. The citation opens the eligibility passage on viewer page 1. |
| Ask which telescope is on Mars. | Insufficient evidence, no citations, and a reformulation hint. |
| Run a second lab against an unused generation port. | Retrieval can succeed. The answer panel reports a provider failure with a recovery hint. |

### Sprint 5 evaluation assessment

Open **Evaluations** after completing a benchmark. Select a candidate run
and a baseline. The default run directory is `eval/runs/` relative to the
repository root. Pass `--evaluation-runs PATH` to the lab server to inspect
another collection. The view loads saved artifacts and uses the CLI's regression
rules for comparisons.

1. Compare two replays and check recall, sentence support, false abstentions
   and the gate verdict against their JSON reports.
2. Select **Flagged only**. Open a question with the keyboard and check its
   reference, observed answer and rule rationale against the saved case.
3. Compare against a run with a measured regression and inspect the metric
   names and deltas. An incompatible split or method displays a comparison
   error. An empty collection displays the command-line next step.
4. Record the run IDs, corpus, assessor, viewport and observations in the
   sprint sign-off. Agent assessment requires the owner's authorization.

### Sprint 7 generalization assessment

Serve the lab on the new dataset, with the answer model running:

```sh
uv run --locked --extra dev python scripts/dev.py lab --port 8769 \
  --manifest tests/fixtures/evaluation/doi_telework_v1/manifest.json \
  --index data/eval/doi-telework.sqlite --collection doi-telework-v1 \
  --storage data/lab/s7-doi-telework \
  --source-pdf tests/fixtures/evaluation/doi_telework_v1/doi-pb-25-01-telework-policy.pdf
```

Open **Evaluations** and select the frozen run. **Results by category**
shows one row per question category and scrolls sideways on a narrow screen.
Each question shows its category, and **Open in Playground** loads a question
of the served dataset so its evidence can be inspected. The frozen questions
are exposed: inspect them, but do not tune against them.

| Scenario | Expected observation |
| --- | --- |
| Select the frozen run. | The category rows equal the "By category" table of its `report.md`. `No answer` shows "—" for the ranking metrics. |
| Select a run saved before per-category reporting. | No category table. The rest of the view is unchanged. |
| Open a question, choose **Open in Playground**, then **Run query**. | The Playground tab opens with the question and its reference answer. The labeled passage is marked in the evidence. |
| Upload the source PDF and ask a question the document answers. | A grounded answer. Each citation opens its passage, and **Open original PDF** opens the cited page. |
| Ask about a rule with an exception. | The answer states the rule and the exception, or the citation makes the omission visible. |
| Ask a question with several readings. | A request to clarify. Publishing one reading is a finding. |
| Ask about something the document does not cover. | Insufficient evidence, no citations and a reformulation hint. |

Record each run in **Assessments** with its verdict. The Sprint 7 record is
in [the lab assessment](benchmarks/s7-doi-telework/lab-assessment.md).

### Recurring sprint checklist

The owner requested this workflow from Sprint 3 onward:

1. Expose the sprint's completed behavior in the smallest useful lab view.
   Keep future features out until their backend exists.
2. Write a short manual scenario with expected evidence and visible outcomes,
   covering the happy path, an empty/unsupported case, and a failure case.
3. Pass backend and UI checks; inspect keyboard use and a narrow viewport.
4. Have a human run the scenario and record a dated assessment tied to exact
   run artifacts, settings, corpus, and application revision.
5. Link defects and unresolved quality findings to issues. Only sign off when
   that sprint's acceptance criteria and manual assessment are satisfied.
   Never substitute an automated smoke run for a human assessment.

| Sprint | Minimal lab extension | Manual assessment focus |
| --- | --- | --- |
| 3 | Query, four-mode evidence comparison, source review, assessment/export | Supporting passages, ranking, provenance, visible failures |
| 4 | Generated answer, packed context, clickable citations, abstention state | Supported claims, correct citations, insufficient evidence |
| 5 | Dataset/run comparisons and error analysis | Regressions, answer and citation quality, reproducibility |
| 6 | System health in the header, with per-component details and retry | Check a healthy setup, point a second lab at an unused generation port, then verify the degraded component, recovery hint and keyboard focus after closing |
| Post-6 | PDF upload workspaces and the redesigned bench | Upload passages, source-page links, re-upload, failure states and a narrow screen ([close-out](benchmarks/post-s6-lab/README.md)) |
| 7 | Per-category results for an evaluation run, and a link from each question to the Playground | The frozen run's category rows against its report, a question's labeled evidence, and live answers on an uploaded PDF: supported, exception, ambiguous and unanswerable |

For Sprint 3, the owner accepted the agent-run live lab check and waived a
separate human assessment after the FMLA profile passed held-out validation.
See [Sprint 3 sign-off](sprint3-validation.md).

## Try your own PDF

Open **Upload PDF**, choose a text-based PDF up to 25 MiB and select **Index
and open**. The lab extracts passages and builds a local index using the
configured embedding model. Ask a question, choose **Compare all 4** or
**Generate answer**, then open a passage or citation to check its original
PDF page. Use **Assessments** to save your verdict against the run.

Refresh the page or reopen a previously indexed file from **Upload PDF →
Local workspaces**. Uploading identical bytes reopens the first copy. Each
document has its own original PDF, index, runs and assessments under
`documents/` inside the lab storage directory. **Back to benchmark** opens
the configured labeled corpus and its evaluation tools. Uploaded documents
have no reference labels, so automatic ranking metrics require a separate
labeled evaluation dataset.
