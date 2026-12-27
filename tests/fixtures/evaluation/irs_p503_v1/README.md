# IRS Publication 503 fixture (second near-miss check)

The check set for the final version of the [#81](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/81)
fix. The [FAA set](../faa_ac107_v1/README.md) became development data after its
results led to a redesign. An agent drafted these questions from the extracted
source text and froze them with a pin before any run on this document. The
owner has not reviewed them.

| Split | Questions | Use |
| --- | ---: | --- |
| `test` | 39 | 15 answerable controls (01–15) and 24 near-miss questions the document does not answer (16–39). Run once on 2026-12-27 ([results](../../../../docs/benchmarks/answer-stage/README.md#wrong-subject-answers)). Now exposed |
| `dev` | 1 | Wiring check |

## Provenance

| Field | Value |
| --- | --- |
| Title | IRS Publication 503, Child and Dependent Care Expenses, for use in preparing 2025 returns |
| Source URL | https://www.irs.gov/pub/irs-pdf/p503.pdf |
| File | `irs-p503-dependent-care-2025.pdf`, committed unmodified |
| SHA-256 | `3a00d0c1a1d6d3a88afdf418b79873f95f6d2de584c330ec67647139c09c5532` |
| Size | 1,326,038 bytes |
| Pages | 20, split into 129 chunks |
| License basis | Work of the U.S. federal government, not subject to copyright (17 U.S.C. § 105) |

It is used here only as evaluation text. Answers produced from it are not tax
advice.

## Rebuild

```sh
uv run --locked --extra dev python scripts/build_generalization_fixture.py --dataset irs_p503_v1 --output-dir <dir>
```
