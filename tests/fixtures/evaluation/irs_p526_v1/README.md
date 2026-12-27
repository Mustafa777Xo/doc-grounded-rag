# IRS Publication 526 fixture (answer-stage development)

Development questions for the answer-stage work (#74–#79, #81). The Sprint 7
telework questions are exposed and must not be tuned against, so these
replace them. They are **not** held-out evidence: a claim of improvement still
needs a fresh question set under the
[generalization protocol](../../../../docs/generalization-evaluation.md).

The questions were drafted by an agent from the extracted source text before
any retrieval or generation run, except seven near-miss unanswerable `dev`
questions (33–39) added after the first runs to test abstention harder. For #81,
12 controls (40–51) and 14 near-miss questions (52–65) were added before any run
on them, and the dataset became `irs-p526-queries.v2`. The owner has not reviewed
the questions.

| Split | Questions | Use |
| --- | ---: | --- |
| `dev` | 65 | Read freely while changing the answer stage |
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
