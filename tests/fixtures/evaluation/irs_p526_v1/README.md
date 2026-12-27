# IRS Publication 526 fixture (answer-stage development)

Development questions for the answer-stage work (#74–#79, #81). The Sprint 7
telework questions are exposed and must not be tuned against, so these
replace them. They are **not** held-out evidence: a claim of improvement still
needs a fresh question set under the
[generalization protocol](../../../../docs/generalization-evaluation.md).

An agent drafted the questions from the extracted source text. The owner has not
reviewed them. The first 32 `dev` questions and the check split predate every
run. Later `dev` additions were:

- 33–39, near-miss unanswerable questions, after the first runs.
- 40–51, controls, and 52–85, near-miss questions, for #81. The last 20 were
  written to be harder, after the first replay withheld 52–65. The dataset then
  became `irs-p526-queries.v2`.

| Split | Questions | Use |
| --- | ---: | --- |
| `dev` | 85 | Read freely while changing the answer stage |
| `test` | 17 | Check split. Run once on 2026-12-27 after the design was frozen ([results](../../../../docs/benchmarks/answer-stage/README.md)). Now exposed |

## Provenance

| Field | Value |
| --- | --- |
| Title | IRS Publication 526, Charitable Contributions, for use in preparing 2025 returns |
| Source URL | https://www.irs.gov/pub/irs-pdf/p526.pdf |
| File | `irs-p526-charitable-contributions-2025.pdf`, committed unmodified |
| SHA-256 | `607011d9065a39b2fa3e08eda90c6313c581c2d4515f00fc23b0ae0a145435ae` |
| Size | 1,498,520 bytes |
| Pages | 40, text layer on every page (no OCR), split into 281 chunks |
| License basis | Work of the U.S. federal government, not subject to copyright (17 U.S.C. § 105) |

It is used here only as evaluation text. Answers produced from it are not tax
advice.

## Rebuild

```sh
uv run --locked --extra dev python scripts/build_generalization_fixture.py --dataset irs_p526_v1 --output-dir <dir>
```

`tests/test_generalization_fixture.py` requires the rebuilt dataset to equal the
committed files and to match `configs/evaluation/irs-p526-v1.pin.json`.
