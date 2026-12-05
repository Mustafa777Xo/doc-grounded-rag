# DOI telework policy fixture (Sprint 7)

The Sprint 7 [generalization protocol](../../../../docs/generalization-evaluation.md)
evaluates the unchanged pipeline on this document. Questions are added only
after owner review and are frozen by the dataset manifest before any run.

## Provenance

| Field | Value |
| --- | --- |
| Title | U.S. Department of the Interior Personnel Bulletin 25-01, Telework Policy |
| Issued | March 4, 2025 |
| Source URL | https://www.doi.gov/sites/default/files/document_hr_policies/pb-25-01-telework-policy-3-3-2025.pdf |
| Retrieved | 2026-12-05 |
| File | `doi-pb-25-01-telework-policy.pdf`, committed unmodified |
| SHA-256 | `f024bd743f46207b06b288e7de7084ee1df97aeba2bb100a9fef785bba3e99c9` |
| Size | 374,127 bytes |
| Pages | 12, single column, text layer on every page (no OCR) |
| License basis | Work of the U.S. federal government, not subject to copyright (17 U.S.C. § 105) |

It is a real agency policy and is used here only as evaluation text. Answers
produced from it are not guidance to Department of the Interior employees.

## Extraction check

On 2026-12-05 every page was parsed with `PdfParser` and `TextNormalizer`
(1,951–3,304 characters per page) and split into 65 chunks with the standard
policy (512 target, 64 overlap, 768 hard maximum). Each page's text begins with
its printed page number. Some words are split by the PDF's kerning, for example
`loc ation` and `W hen`. Evidence excerpts quote the extracted text exactly, so
labels match what the pipeline indexes.

## Rebuild

```sh
uv run --locked --extra dev python scripts/build_generalization_fixture.py --output-dir <dir>
```

The builder checks the PDF's SHA-256, then parses, normalizes and chunks it as
CLI ingestion does. `tests/test_generalization_fixture.py` requires the
rebuilt chunks to equal the committed `chunks.jsonl`. The builder writes
`queries.jsonl` and `manifest.json` only once the owner-approved
`questions.json` exists; the dataset pin is committed with them.
