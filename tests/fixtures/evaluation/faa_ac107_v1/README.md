# FAA Advisory Circular 107-2A fixture (near-miss check)

A check set for [#81](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/81):
answers about a neighboring subject. An agent drafted the questions from the
extracted source text and froze them with a pin before any run on this document.
The owner has not reviewed them.

| Split | Questions | Use |
| --- | ---: | --- |
| `test` | 30 | 14 answerable controls (01–14) and 16 near-miss questions the document does not answer (15–30). Run once on 2026-12-27 ([results](../../../../docs/benchmarks/answer-stage/README.md#wrong-subject-answers)), then used as development data. Now exposed |
| `dev` | 2 | Wiring checks |

## Provenance

| Field | Value |
| --- | --- |
| Title | AC 107-2A, Small Unmanned Aircraft System (Small UAS), dated 2021-02-01 |
| Source URL | https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_107-2A.pdf |
| File | `faa-ac-107-2a-small-uas.pdf`, committed unmodified |
| SHA-256 | `9787897fb128e26a737b2d429cca57b83a81cfe2f0019a852f72111ee0b559d5` |
| Pages | 104, split into 396 chunks |
| License basis | Work of the U.S. federal government, not subject to copyright (17 U.S.C. § 105) |

It is used here only as evaluation text, not as flying advice.

## Rebuild

```sh
uv run --locked --extra dev python scripts/build_generalization_fixture.py --dataset faa_ac107_v1 --output-dir <dir>
```
