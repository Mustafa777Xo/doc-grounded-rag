# Sprint 7 Execution Board

Goal: measure how the unchanged pipeline generalizes to a document it has never
seen, using fresh questions frozen before any system run, and report retrieval,
answer, clarification and abstention quality separately.

Duration: 3-4 days

Status: complete on `dev` on 2026-12-26, with one exit criterion not met
(upload header stripping, #53). See the [sign-off evidence](#sign-off-evidence).
History:

- 2026-12-05: S7-01 to S7-04 and S7-06 were done on the macOS host and
  committed locally, but never pushed.
- 2026-12-07 and 2026-12-08: on the Windows host the owner closed the project
  at [v0.1.0](../../CHANGELOG.md), recorded Sprint 7 as deferred with no work
  run, and closed its issues (#53, #59, #61–#70) as not planned. v0.2.0 then
  renamed the package to `doc_grounded_rag`.
- 2026-12-26: the macOS work was rebased onto v0.2.0. The 65-chunk corpus
  rebuilds identically under the renamed package. The owner accepted all 33
  questions the same day and they were frozen before any run.

The working protocol is [generalization-evaluation.md](../generalization-evaluation.md).
The longer [Windows draft](../benchmarks/s7-generalization/protocol.md) was
never approved and is kept for reference.

Suggested GitHub labels: `sprint-7`, `evaluation`, `generalization`, `lab`

## Delivery and verification

| Work | Issue | Delivered | Evidence |
| --- | --- | --- | --- |
| S7-01 | #61 | Predeclared protocol, metrics and reporting rules | [Protocol](../generalization-evaluation.md) committed before any question; `exception` category and per-category report table |
| S7-02–03 | #62, #63 | Public-domain source document and versioned corpus | DOI PB 25-01 [fixture and provenance](../../tests/fixtures/evaluation/doi_telework_v1/README.md); 65 chunks rebuilt byte-identically by `scripts/build_generalization_fixture.py`; manifest and pin follow with the frozen questions |
| S7-04–05 | #64, #65 | Source-only questions, owner review and frozen pin | 30 held-out + 3 dev questions drafted without any system run; the owner accepted all 33 on 2026-12-26 ([review record](../benchmarks/s7-doi-telework/README.md)); frozen by `configs/evaluation/doi-telework-v1.pin.json` (`14e37147…1464d`) before any run |
| S7-06 | #66 | Pinned answer model on the macOS arm64 host | llama.cpp `b12857-2f94007cc`, GGUF SHA-256 `6a1a2eb6…9407e`, CPU only on Apple M2 8 GiB; `health` all ready; benefits dev replay `c3ba8e0e65d7453f8a9955646d28c416` passed `compare` against the Sprint 5 baseline with no regressions before the rename. Replay on v0.2.0 at `25056fd` on 2026-12-26: run `1fa7eed0c3e24166a5d42bbe0713d880` passed `compare` with no regressions, and all 16 outcomes and answer texts match the earlier run |
| S7-07–08 | #67, #68 | Single frozen evaluation run and error analysis | Run `8d429e903bf2464e96294c5fe457402b` at `b3a920b` on 2026-12-26: [results](../benchmarks/s7-doi-telework/results.md). No false answer; a usable answer on 9 of 26 answerable questions by agent reading; 10 withheld; one malformed model reply (a result, not rerun). Seven failure classes analyzed from the run artifacts and filed as #73–#79; no label changed |
| S7-09 | #53 | Repeated header and footer lines stripped from uploads | Not merged: the experiment removed headers from 42 passages but regressed retrieval on the owner's 50-page policy PDF; measurements in the closing comment on #53 |
| S7-10 | #69, #59 | Lab checkpoint, answers on uploads, manual assessment | **Evaluations** shows results by category and opens a question in the Playground. Owner-authorized agent assessment on 2026-12-26, not a human review: [lab assessment](../benchmarks/s7-doi-telework/lab-assessment.md). The frozen run's category rows equal its report. On the uploaded PDF, four live answers (runs `7737d968…`, `b4fcaf4b…`, `bbcac629…`, `c7df25c1…`): every citation opened the correct original page; the exception and the unanswerable question passed, the supported answer quoted a neighbouring sentence (#75) and the ambiguous question got no clarification (#77) |
| S7-11 | #70 | Results, roadmap update and sign-off | [Results with limitations](../benchmarks/s7-doi-telework/results.md#limitations), [roadmap](../limitations-and-roadmap.md) and the sign-off below |

## Measurement rules

These rules are fixed before the new questions exist. The
[generalization protocol](../generalization-evaluation.md) details the
question composition, run steps, reporting and follow-up rules.

- The pipeline under test is `main` at the sprint start: pinned embedding and
  reranker revisions, the standard chunking policy and the application
  defaults (20/20/60/20/5). No model, prompt, budget or chunking change is made
  in response to the new results during this sprint.
- Questions are drafted from the source text only. Nobody runs retrieval or
  generation on them before the owner approves them and their manifest hash is
  committed. The whole set is held out; there is no tuning split.
- The frozen set is evaluated once with all four retrieval modes and with
  answer generation. Failed, abstained and no-answer cases stay in the report.
  A rerun is allowed only for an operational failure and must be recorded.
- Report each category separately with sample counts: ordinary answerable
  questions, multi-clause exceptions, ambiguous questions that need
  clarification, and unanswerable questions. Aggregates never hide a category.
- The benefits development results are context, not a target. Differences are
  described as measurements on one document, not as general claims.
- Findings become issues for a later development experiment. Exposed
  Sprint 7 questions can never serve as fresh held-out data again.

## Playground and manual-assessment checkpoint

Follow [the shared lab workflow](../lab.md#required-checkpoint-at-every-sprint-end).
The smallest useful extension is the new dataset's frozen run in the
**Evaluations** tab, with per-category results and links to each question's
evidence, plus generated answers on an uploaded PDF (#59). The manual
assessment covers a supported answer, an exception, a clarification and an
abstention on the new document. Automated checks do not replace it.

## Scope Boundaries

- In scope: one new public-domain policy document, a reviewed and frozen
  question set, the answer model on the macOS host, a single measured run,
  error analysis, upload header stripping (#53) and answers on uploads (#59).
- Out of scope: tuning against the new questions, model or prompt changes,
  OCR, multi-document corpora, multi-user hosting.

## Assumptions and Risks

- Assumption: a suitable text-based federal policy PDF can be committed with
  provenance, because works of the U.S. federal government are public domain
  (17 U.S.C. § 105).
- Assumption: Qwen2.5-1.5B-Instruct Q4_K_M runs in llama.cpp on the macOS
  arm64 host within the documented timeouts.
- Risk: the same author drafting the document's questions and knowing the
  system can bias the set. Mitigation: source-only drafting, owner approval,
  and freezing before any run.
- Risk: macOS results differ from the Windows reference host. Mitigation:
  record the host, runtime build and model digest with every run.
- Risk: a small question set gives wide uncertainty. Mitigation: report
  sample counts and per-question outcomes, not just means.

## Ticket Backlog (Task-by-Task)

### S7-01 - Predeclare the generalization protocol

- Type: `evaluation`
- Dependencies: Sprint 5 evaluation contracts, this board's measurement rules
- Tasks:
  - document metrics, categories, sample-count reporting and the single-run rule
  - define how the report separates retrieval, answer, clarification and abstention outcomes
  - define the follow-up thresholds that open issues (for example a missed labeled passage at final k)
- Definition of Done:
  - protocol committed before the question set exists
  - report schema or extension identified in the existing evaluation code

### S7-02 - Select the public-domain source document

- Type: `data`
- Dependencies: S7-01
- Tasks:
  - choose a text-based U.S. federal policy PDF of roughly 10-40 pages with eligibility rules, numeric limits, definitions and exceptions, outside the benefits and FMLA domains
  - record source URL, retrieval date, SHA-256, page count and public-domain basis
- Definition of Done:
  - document committed as a fixture with a provenance note
  - text extraction checked page by page; no OCR required

### S7-03 - Build the versioned corpus

- Type: `data`
- Dependencies: S7-02
- Tasks:
  - ingest with the standard chunking policy and write a dataset manifest and pin
  - add a reproducible fixture builder and validation test
- Definition of Done:
  - corpus hash and chunk IDs stable across rebuilds and platforms
  - dataset validator passes with an empty question set placeholder or staged questions

### S7-04 - Draft questions from the source text only

- Type: `evaluation`
- Dependencies: S7-03
- Tasks:
  - draft grouped questions covering exact terms, paraphrases, definitions and acronyms, numeric limits, multi-clause exceptions, negative answers, ambiguity and missing evidence
  - write relevance labels, exact evidence excerpts and reference answers without running retrieval or generation
- Definition of Done:
  - review worksheet lists every question with its evidence and page
  - no system output exists for these questions

### S7-05 - Owner review and freeze

- Type: `evaluation`
- Dependencies: S7-04
- Tasks:
  - owner accepts, edits or rejects each question against the source
  - commit the final questions, manifest and pin before any run
- Definition of Done:
  - review decisions recorded with the owner as reviewer
  - frozen pin hash committed; later edits require a new dataset version

### S7-06 - Run the pinned answer model on the macOS host

- Type: `infrastructure`
- Dependencies: none (parallel with S7-02–05)
- Tasks:
  - install llama.cpp and download the pinned Qwen2.5-1.5B-Instruct Q4_K_M GGUF revision
  - verify the GGUF digest, start the loopback server and confirm readiness
  - replay the benefits development benchmark to check the host before the frozen run
- Definition of Done:
  - runtime build, model digest and host recorded
  - `scripts/dev.py health` reports the generator ready

### S7-07 - Run the frozen evaluation once

- Type: `evaluation`
- Dependencies: S7-05, S7-06
- Tasks:
  - run retrieval in all four modes and answer generation on the frozen set
  - persist every case, including failures and abstentions
- Definition of Done:
  - versioned report with per-category metrics, sample counts and per-question outcomes
  - run IDs, host, runtime and dataset fingerprints recorded

### S7-08 - Analyze errors by source span and claim

- Type: `evaluation`
- Dependencies: S7-07
- Tasks:
  - classify misses as retrieval, packing, generation, citation, clarification or abstention errors
  - check answers on multi-clause rules for omitted exceptions
- Definition of Done:
  - each finding linked to an issue with question IDs and run IDs
  - no labels changed to match system output

### S7-09 - Strip repeated header and footer lines from uploaded passages (#53)

- Type: `ingestion`
- Dependencies: none
- Tasks:
  - remove lines repeated on at least a third of pages from within upload passages, keeping offsets exact
  - measure before and after on a multi-page PDF
- Definition of Done:
  - upload-only change; benchmark and CLI chunking unchanged and regression snapshot intact
  - tests cover header, footer and page-number variants

### S7-10 - Lab checkpoint and answers on uploads (#59)

- Type: `lab`
- Dependencies: S7-06, S7-07, S7-09
- Tasks:
  - show the frozen run and its categories in the Evaluations tab
  - verify generated answers and citations on an uploaded PDF
  - define expected observations and record the manual assessment
- Definition of Done:
  - UI checks pass; one live cached-model browser query verified
  - manual assessment recorded against exact run IDs

### S7-11 - Results, roadmap and sign-off

- Type: `docs`
- Dependencies: S7-08, S7-10
- Tasks:
  - publish results with limitations and update the roadmap
  - link open findings to issues
- Definition of Done:
  - sign-off evidence on this board and in AGENTS.md

## Execution Order

1. S7-01
2. S7-02, then S7-03 (S7-06 and S7-09 in parallel)
3. S7-04
4. S7-05
5. S7-07
6. S7-08 and S7-10
7. S7-11

## Sprint 7 Exit Criteria

- A fresh, owner-approved question set on a new public-domain document is frozen before any run.
- One recorded evaluation reports retrieval, answers, clarifications and abstentions separately with sample counts.
- Every failure category has an issue; no tuning used the new questions.
- Upload passages no longer carry repeated headers and footers, and answers on uploads are verified.
- The lab shows the run, and a manual assessment is recorded.

## Sign-off evidence

| Exit criterion | Status | Evidence |
| --- | --- | --- |
| Fresh, owner-approved questions frozen before any run | Met | 33 questions accepted on 2026-12-26 and frozen at `b3a920b`; [review record](../benchmarks/s7-doi-telework/README.md) |
| One recorded evaluation with separate counts | Met | Run `8d429e903bf2464e96294c5fe457402b`; [results](../benchmarks/s7-doi-telework/results.md) by category |
| Every failure category has an issue; no tuning | Met | #73–#79 are open. Between `main` (`6004e6d`) and the run commit, the only package changes are evaluation code: categories, reporting and the fixture builder |
| Uploads without repeated headers, and verified answers on uploads | **Partly met** | Answers on an uploaded PDF were verified (#59). Header stripping regressed retrieval and was not merged (#53) |
| Lab shows the run, and an assessment is recorded | Met | [Lab assessment](../benchmarks/s7-doi-telework/lab-assessment.md), an owner-authorized agent assessment and not a human review |

Checks on macOS arm64 at `72daee9`: `check` (603 passed, two opt-in skips,
91.13% coverage), `noop`, `smoke`, both real-model tests (`models`), `health`
with all components ready, and the lab format check, build and 14 browser
tests.

The sprint answered its question: the guardrails held on an unseen document,
but the answers were usable for 9 of 26 answerable questions. It did not
improve the pipeline, by design.
