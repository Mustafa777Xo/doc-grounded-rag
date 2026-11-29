# FMLA fusion candidate retention

The previous profile truncated 10 dense and 5 keyword hits to 10 fused passages.
With disjoint channel lists this can discard five passages before the reranker
sees them. The FMLA profile now admits up to 15 unique passages and still
returns five. Reciprocal rank fusion orders the union and deduplicates hits.
This bound preserves both channels for any overlap and requires no query-specific
rule. [Profile](../../../configs/retrieval/fmla-full-union.env)

On seven development questions the 15-candidate run preserved the control’s
final recall (1.000), MRR (1.000) and nDCG (0.941) on six answerable questions.
Reranked p95 was 355 ms, and a repeat gave the same rankings and metrics at
289 ms p95. The control measured 511 ms in this development session. These
single-run timings do not establish a speed advantage for either configuration.

Commit `01fffc8` fixed the settings, source labels and queries before scoring.
The ten new questions cover family relationships, military family leave,
enforcement and insurance. Eight have supporting evidence. Two ask for
information absent from the guide. Codex authored and source-checked these
questions. The earlier scored FAQ queries were excluded.
The government publications informed the topic selection. [DOL worker FAQ](https://www.dol.gov/agencies/whd/faq/workers) · [DOL family relationship fact sheet](https://www.dol.gov/agencies/whd/fact-sheets/28b-fmla-in-loco-parentis)

| Fresh test check | Observation | Result |
| --- | --- | --- |
| Candidate evidence retention | Every hybrid candidate set equalled the union of its channel results, across all 10 queries. Mean recall was 0.7292 dense, 0.5625 keyword and 0.7292 hybrid. | Passed |
| Strict gain in MRR or nDCG | Reranking raised MRR from 0.6813 to 0.6875. nDCG fell from 0.7054 to 0.6994. | Passed on MRR |
| Query failures | Zero across all four final modes. | Passed |
| Reranked p95 ≤ 400 ms | 465.5 ms. First request 574.4 ms. Subsequent requests 205.3–332.4 ms. | Failed |

Local verification processes overlapped the timed test. The recorded p95
includes first model use per the predeclared rule. The next experiment should
isolate cold-start cost on development data with the host otherwise idle.
Issue #43 remains open. This profile is available in the local lab. The fresh
questions are now exposed and available for diagnosis only.
[Frozen settings](freeze.json) · [Per-query ranks, metrics and gates](results.json)

With the FMLA v2 index and built lab in place, run this from the repository root:

```sh
uv run --locked --extra dev --env-file configs/retrieval/fmla-full-union.env python -m rag.lab.server --port 8769 --manifest data/eval/fmla-v2/dev-manifest.json --index data/eval/fmla-v2/retrieval.sqlite --collection fmla-v2 --source-pdf data/pdfs/fmla-employee-guide.pdf --storage data/lab/fmla-dev-v2
```

## First-request latency on development questions

Six serial trials used the seven development questions, cached models, the
frozen full-union settings and a fresh Python process each time. Each trial
ran the evaluator’s normal dense, keyword, hybrid and hybrid-rerank sequence.
The profiler timed the real local model loaders inside the existing stage timers.
Tests and builds ran after the trials. All four modes reproduced the reference
rankings and metrics in every trial.

| CPU inference threads | First hybrid-rerank request per trial (ms) | Median of the following six per trial (ms) | Seven-query p95 per trial (ms) |
| --- | --- | --- | --- |
| Host default (10) | 505, 461, 526 | 224, 250, 262 | 432, 406, 455 |
| Four | 457, 566, 790 | 318, 329, 419 | 423, 522, 688 |

At the default thread count, loading the embedding model and cross-encoder
accounted for 250–277 ms of the first reranked request. Initialization occurs
once per mode. The first **dense** query in a newly started Python process
took 15.4–19.9 seconds in the control trials, including first-time dependency
imports. The reranked timings above occur later in that same process.

The trials ran on a busy Windows host. During a separate one-minute quiet-window
check, every five-second CPU sample exceeded 61%, above the predeclared 15%
threshold for starting an idle-host control. The four-thread trial series ran
after the default series, with varying background load. It offered no measured
benefit here. The application and lab keep their existing settings. The prior
held-out result and 400 ms budget still stand. A quieter host window is needed
to distinguish scheduling delays from intrinsic startup cost.
[Per-query stage times, CPU samples, and fingerprints](dev-latency.json)

To reproduce one development trial from the repository root, use a new output
path for each process:

```sh
uv run --offline --locked --extra dev --env-file configs/retrieval/fmla-full-union.env python scripts/profile_retrieval_latency.py --manifest data/eval/fmla-v2/dev-manifest.json --index data/eval/fmla-v2/retrieval.sqlite --collection fmla-v2 --output data/eval/fmla-v2/latency-local-1.json
```

For the four-thread comparison, set both `OMP_NUM_THREADS` and `MKL_NUM_THREADS`
to 4 in that process environment. The report records the actual PyTorch thread
counts, per-query timing, measured loader time, and full comparison output.

### Quiet-start control

Three new processes ran the same offline development comparison with the default
10 inference threads. Each started on the first available five-second Windows
CPU sample at or below 15%. The evaluator included the first model load per
mode. All 28 query/mode combinations in each trial reproduced the earlier
passage order and metrics. The configuration, dataset, index and software
environment matched the previous control.

| Trial | CPU before start | First reranked request | Median of next six | Seven-query p95 |
| --- | ---: | ---: | ---: | ---: |
| 1 | 12.13% | 399.24 ms | 153.84 ms | 332.35 ms |
| 2 | 11.24% | 284.77 ms | 173.58 ms | 252.86 ms |
| 3 | 11.76% | 319.12 ms | 174.42 ms | 297.36 ms |

All three development trials met the 400 ms budget. CPU sampling covered the
lead-up to each trial, so these measurements establish performance after a
quiet start. The interactive lab already reuses loaded models across requests.
The existing settings and first-load timing policy carry forward to the next
validation. Issue #43 still needs a one-time pass on fresh, independently
reviewed held-out questions under documented host conditions. The previous
held-out p95 remains 465.5 ms. [Per-query timings and CPU samples](dev-quiet-start.json)
