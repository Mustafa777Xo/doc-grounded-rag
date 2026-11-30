# Sprint 6 release evidence

The release replay uses the fictional benefits development split, a new SQLite
index built from its 14 versioned chunks and a fresh, locked Python environment.
The checkout reused the machine's pinned model cache and loopback llama.cpp
server. Model installation and index rebuilding are documented in the
[demo guide](../../demo-guide.md).

On 2026-11-30, implementation `deee96a` completed run
`c26794bbfb8847abad6872c6a0080d85` in 178.45 seconds on the Windows i7-1355U
reference laptop with 15.7 GiB RAM. The median query took 9.73 seconds and p95
was 12.34 seconds, counting retrieval and generation. These are measurements
from one 16-question run. The GGUF digest and llama.cpp build matched the
demo guide. There were 12 grounded answers, two clarification requests, two
correct out-of-scope abstentions and zero operational errors or gate regressions.

## What the gate checks

The [machine-readable sample](demo.json) includes a source-supported eligibility
answer, a clarification about leave and an abstention on an unrelated discount.
The [evaluation report](report.md) records all 16 questions. Compare the
retrieval and answer metrics with the
[Sprint 5 baseline](../../../configs/evaluation/benefits-qwen-dev-quality.baseline.json).
This replay measures regression on known questions. Generalization to an
unseen policy remains an [open evaluation task](../../limitations-and-roadmap.md).

## Playground assessment

The owner authorized an agent assessment. In Chromium at 390 × 844, the lab
returned HTTP 503, identified the disconnected generator and kept the other
four components ready. Restoring connectivity to the same local model and
choosing **Check again** returned HTTP 200 with five ready components. Escape
returned keyboard focus. At 1360 × 900 the agent generated the eligibility
answer, opened its citation and matched the 60-day condition on page one.
The lab and generation records shared run ID `936ebd1da33e4c6f84045065e1611f91`.
Assessment `8ace92e6632e4deb89042ace7c51d264` recorded a pass under
`Codex (Sprint 6 agent assessment)`.

## Hosted release gate

The [implementation push](https://github.com/Mustafa777Xo/doc-grounded-rag/actions/runs/46403193141)
ran one Ubuntu feedback job. The full compatibility matrix runs on the release
PR. A matching merge tree reuses that result. A direct push to the unprotected
main branch still receives the full gate.

The [first release PR](https://github.com/Mustafa777Xo/doc-grounded-rag/actions/runs/46404859971)
passed all three Python jobs and Chromium. Its [main push](https://github.com/Mustafa777Xo/doc-grounded-rag/actions/runs/46405285672)
repeated them because GitHub cleared the workflow run's associated PR list on
merge. The corrected route reads the head SHA from the merged PR, finds the
successful PR workflow at that SHA and checks the merged tree against the
tree recorded by its successful browser job.
