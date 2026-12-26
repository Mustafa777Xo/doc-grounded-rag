# Sprint 7 lab assessment

The owner authorized an agent assessment on 2026-12-26. It is not a human
review. Claude drove Chromium against the loopback lab on the Sprint 7 host
(Apple M2, 8 GiB, macOS 26.2 arm64) with the pinned embedding, reranker and
answer models. The lab ran `dev` at `f5f92ab` plus the change that adds this
record. The scenarios and expected observations are in
[the lab guide](../../lab.md#sprint-7-generalization-assessment).

[Results of the frozen run](results.md) · [per-question report](report.md)

## What the lab gained

- **Evaluations** shows a run's results by question category, from the same
  `by_category` summary as the written report.
- Each question shows its category. **Open in Playground** loads a question
  of the served dataset, so its labeled evidence is one step from its score.

## Frozen run in the Evaluations tab

Run `8d429e903bf2464e96294c5fe457402b`, benchmark workspace.

| Check | Observation |
| --- | --- |
| Category table | Six rows. Every value equals the "By category" table in [report.md](report.md) at three decimals. `No answer` shows "—" for Recall, MRR and reference F1. |
| Older run | Benefits replay `c3ba8e0e65d7453f8a9955646d28c416`, saved before per-category reporting, shows no category table. |
| Question to evidence | `telework-17` opened by keyboard, then **Open in Playground** and **Run query** (retrieval only, run `e75a9d9b174c410189fc708419691d7c`). The labeled page-10 passage ranked first (RR 1.0) on the same index as the frozen run (`0466faa5…76de`). The passage holds the rule and both exceptions, so the frozen answer "Dependent Care." is a generation failure ([#75](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/75), [#76](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/76)), not a retrieval miss. |
| Narrow screen | At 390 × 844 the page has no horizontal overflow. The category table scrolls inside its own region, which takes keyboard focus. |
| Browser console | No errors. |

## Generated answers on an uploaded PDF (#59)

The DOI telework PDF was uploaded through **Upload PDF**. Upload chunking
(`sentences+min160+drop-repeated-lines.v1`) gave 75 passages, so this
workspace is not the 65-chunk benchmark index and its answers are not
comparable with the frozen run. The four questions were written for this
check and are not among the 33 frozen ones. Each used hybrid + reranker and
**Generate answer** with the answer model on loopback llama.cpp.

| Question | Run | Observation | Verdict |
| --- | --- | --- | --- |
| Supported: "Do I need a new telework agreement if I get a new supervisor?" | `7737d9689fea4158b106debf64a7449b`, 7.4 s | Grounded answer, one citation to page 9. The cited passage contains the rule. The quoted sentence is the neighbouring one about approved changes, not the one that requires a new DI-3457 for a new supervisor, so the reader must open the citation to get the answer. | Mixed |
| Exception: "During unscheduled telework, what must I do if I don't have enough work to complete?" | `b4fcaf4b53c24d1ba38809748706aa4a`, 7.7 s | Correct: report to the official worksite or request unscheduled leave. One citation to page 12. | Pass |
| Ambiguous: "When does it have to be completed?" | `bbcac62988144b2bb109c81eb87a5f1e`, 7.0 s | One reading (a new DI-3457 on a new supervisor or position) was published as a grounded answer with a correct page-9 citation. No request to clarify. | Fail |
| Unanswerable: "How many days of annual leave do teleworkers earn each year?" | `c7df25c1bec24d598889cdf04123e403`, 3.9 s | Insufficient evidence, no citations, a reformulation hint, reason `model_abstained`. The five retrieved passages stay inspectable. | Pass |

Citations: each of the three cited sentences is on its cited page of the
original PDF (checked against the page text). **Open original PDF** returned
the uploaded file (HTTP 200) at `#page=9` and `#page=12`, and Escape returned
focus to the citation. Uploads have no reference labels, so the workspace
showed no Label review tab and no ranking metrics.

The five verdicts are saved in the lab's **Assessments** tab under an agent
reviewer name that says it is not a human review. Runs and assessments stay
under ignored `data/lab/s7-doi-telework/` on the host.

## Findings

Four questions on one document are observations, not measurements.

- The supported answer quoted a sentence next to the one that answers the
  question. This is the quote-selection weakness of
  [#75](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/75).
- The ambiguous question was answered with one reading, as in
  [#77](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/77).
- The page-12 passage begins with the page number "12". Upload chunking
  removes passages made only of repeated lines, not page numbers inside a
  passage ([#53](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/53),
  not merged).
- All three published answers came from the focused-quote path, as in the
  frozen run.

No new failure class appeared, so no new issue was opened.

## Checks

On the same host: `scripts/dev.py check` (603 passed, two opt-in skips,
91.13% coverage), `noop`, and from `lab/` the format check, typed build and
Playwright suite (14 passed). The new browser test covers the category
table, a narrow viewport and **Open in Playground** with mocked responses;
the new Python test covers the server's category summary.
