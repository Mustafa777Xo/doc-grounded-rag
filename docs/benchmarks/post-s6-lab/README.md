# Post-Sprint-6 lab close-out

After the Sprint 6 merge, `dev` gained PDF upload workspaces (`0fe877f`), a
redesigned retrieval bench (`8098249`) and cleaner passage boundaries for
uploads (`2fc128e`). They had no issue, sprint entry or manual assessment.
This page records their close-out.

## Changes in the close-out

- `1a25850` splits `lab/src/main.tsx` (1,550 lines) into focused components;
  `main.tsx` keeps app state and layout (581 lines). The normalized DOM of 12
  lab views (all tabs, the inspector, a generated answer, an upload workspace,
  mobile, a missing index and failures) was identical before and after. The
  Playwright suite passed 65 of 65 over five repeats; the unchanged code also
  passed 39 of 39 over three.
- `900aa2d` fixes two bugs found in an independent code review:
  - Re-uploading a PDF built before upload chunking was versioned rebuilt it
    and copied its runs, assessments and reviews. The new chunking changed the
    dataset hash, so the copies disappeared from the UI and export. Identical
    bytes now always reopen the existing workspace.
  - One unreadable `document.json` made `/api/bootstrap` fail for every
    workspace. Unreadable manifests are now skipped. The new test fails on the
    previous server code.

Checks on macOS arm64 at `900aa2d`: `scripts/dev.py check` (593 passed,
two opt-in skips, 89.93% coverage), `noop` and the lab's format check, typed build and
Playwright suite. Both real-model tests (`scripts/dev.py models`) passed
offline earlier the same day at `2fc128e`; the close-out does not change model
code.

## Agent assessment

The owner authorized an agent assessment on 2026-12-05. It is not a human
review. Claude drove Chromium against the loopback lab at `900aa2d` on an
Apple Silicon Mac with the pinned cached embedding and reranker models. No
llama.cpp server was running, so the answer model was offline throughout.

| Check | Observation |
| --- | --- |
| Benchmark after the split | `benefits-08`, run `4572528180fb432dbc60848867b7db65`: keyword and hybrid + reranker ranked the labeled page-4 appeal passage first (RR 1.0); dense and hybrid ranked the page-3 claims passage first (RR 0.5). Matches the run before the split. The inspector showed the rerank move from hybrid #2 to #1, and Escape returned focus to the passage. |
| Upload | A fictional six-page travel policy with a running header and page footer gave six passages: none header-only, footer-only or starting mid-word. |
| Supported question | Mileage, run `08cf013a97154613b5d3b5ec36cce81e`: all four methods ranked the page-3 mileage passage first. Ranking metrics were shown as unavailable. The inspector's link returned the original PDF (HTTP 200) at page 3. |
| Unsupported question | Gym discount, run `f3107590100043f3b535b3525183abb4`: nearest passages were returned without claiming an answer. |
| Failure | Generate answer, run `30ba08466d4d4dfd96dcb5bad0791535`: "Generation failed" with recovery guidance; retrieved evidence and the earlier comparison stayed visible. |
| Re-upload and reload | Identical bytes reopened the same workspace, listed under Local workspaces. |
| Narrow screen | At 390 × 844, no horizontal overflow; the question field was in view. |

Verdicts recorded in the lab: **pass** for the benchmark run and **mixed**
for the upload run. Generated answers on uploads were not verified on this
host, and repeated header and footer lines remain inside every passage.

## Open findings

- [#53](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/53) Strip repeated headers and footers from inside uploaded passages.
- [#54](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/54) Store upload chunking as the policy object and corpus hash.
- [#55](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/55) Separate shared lab models from per-workspace state.
- [#56](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/56) Route lab GET requests through a table.
- [#57](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/57) Replace the global document-mode flag with workspace capabilities.
- [#58](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/58) Oversized uploads reset the connection instead of returning 413.
- [#59](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/59) Verify generated answers on uploaded PDFs with a live answer model.
