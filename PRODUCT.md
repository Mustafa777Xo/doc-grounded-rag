# RAG Lab

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

The project owner and developers manually testing the document-grounded RAG
pipeline on their own development machines. The owner confirmed that comparing
retrieval methods and inspecting evidence is the dashboard's primary task.

## Product Purpose

Make retrieval behavior inspectable: ask a question, compare dense, keyword,
hybrid, and reranked results, inspect source provenance, and record observations.
Support human review of benchmark labels independently of retrieved rankings.

## Operating Context

Local development playground for Sprint 3, extended at the end of each future
sprint with the UI and manual assessment needed for that sprint. React and
Headless UI adapt the existing Python service. The server binds to loopback;
inference uses cached local models. Builds and agent setup must travel between
Windows, Linux, macOS, and differently named checkout directories.

## Capabilities and Constraints

- Four retrieval modes, per-run candidate budgets, ranking metrics for eligible
  labeled queries, full evidence and score inspection, JSON exports.
- A 28-question synthetic benchmark: 16 development questions and 12 test
  questions, backed by 14 source chunks. Human label review is still required.
- Append-only local review events and run-linked manual assessments. Preserve
  existing local data; never invent human review or assessment.
- Sprint 3 quality validation remains open. The exposed test set cannot become
  fresh held-out evidence. UI improvements do not establish ranking improvement.
- Generate a strict, cited answer from one selected retrieval mode and inspect
  its packed passages, abstention reason or provider failure.
- Compare saved benchmark runs and inspect flagged questions against their
  reference answers in the Evaluations tab.
- No hosted fonts, runtime inference APIs, public deployment, or login required
  to use the lab. Preserve keyboard navigation and narrow-screen usability.

## Brand Commitments

The owner requested Impeccable's dashboard design guidance instead of generic UI.
Headless UI remains the accessible component foundation.

## Evidence on Hand

Existing implementation in `lab/` and `src/doc_grounded_rag/lab/`; benchmark fixtures under
`tests/fixtures/evaluation/benefits_v1/`; quality findings and review protocol in
`docs/sprint3-validation.md` and `docs/lab.md`.

## Product Principles

- Evidence and method comparison lead the workspace.
- Actual run data determines every metric, result, and status.
- Label correctness and system quality are separate human judgments.
- Expose uncertainty and failures where the user makes the decision.
