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
