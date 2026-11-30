# Sprint 6 Execution Board

Goal: harden the system for reliable real-world usage and package the project as a strong applied-ML portfolio artifact.

Duration: 2-3 days

Suggested GitHub labels: `sprint-6`, `hardening`, `reliability`, `observability`, `docs`, `portfolio`

## Delivery and verification

| Work | Delivered | Evidence |
| --- | --- | --- |
| S6-01–04 | Reference-host objectives, validated profiles, bounded waits and retries, component readiness | [Operations runbook](../operations-runbook.md) |
| S6-05–06 | Versioned readiness and demo JSON, CLI exit codes, run IDs shared by answers and stage events | [Demo guide](../demo-guide.md) |
| S6-07 | One local release command and change-aware hosted checks | [Release gate](../operations-runbook.md#release-and-ci) |
| S6-08 | Clean-checkout model replay and assessed playground recovery | [Release evidence](../benchmarks/s6-release/README.md) |
| S6-09–10 | Architecture, measured tradeoffs, remaining risks and next experiments | [Case study](../architecture-case-study.md) and [roadmap](../limitations-and-roadmap.md) |

## GitHub Actions policy

| Event | Checks |
| --- | --- |
| Push to `dev` | For Python changes, run lint, formatting, types and focused Ubuntu regression tests. Start with the existing answer-pipeline and quality-evaluation tests for generation changes. |
| Open or update a PR targeting `main` | Run the full Python checks on Ubuntu, macOS and Windows, plus the playground build and browser tests on Ubuntu. Test the proposed merge result. |
| Push to `main` | Reuse a successful PR gate only when the merged tree matches the one it tested. Otherwise run the full gate, including on direct pushes. |
| Merge queue | Run the full gate on the proposed merge group. |
| Manual dispatch | Allow the full suite on a selected branch for compatibility investigations. |

The PR gate preserves the existing compatibility and playground check names.
GitHub reported `main` as unprotected during rollout, so the direct-push
validation path is necessary.
New revisions supersede older runs on the same PR. The release suite
distinguishes a provider outage from insufficient evidence, rejects a valid
quote from the wrong passage and verifies a second public indexing command
writes zero unchanged chunks.

## Playground and manual-assessment checkpoint

From Sprint 3 onward, the owner requires the smallest useful local Headless UI
lab extension for each sprint, followed by a recorded human manual assessment.
Follow [the shared lab workflow](../lab.md#required-checkpoint-at-every-sprint-end).
Automated browser checks and model smoke runs do not replace human assessment or
that sprint's quality criteria. Record defects against exact run artifacts and
carry their issue links into the sign-off record. For Sprint 6 the owner
authorized a recorded agent assessment. Its findings and run IDs are in the
[release evidence](../benchmarks/s6-release/README.md).

## Scope Boundaries

- In scope: reliability controls, operational safeguards, logging/monitoring baseline, packaging and interface polish, reproducible demos, and portfolio-grade documentation.
- Out of scope: major model architecture changes, large-scale infra deployment, enterprise-grade auth/multi-tenancy.

## Assumptions and Risks

- Assumption: Sprints 1-5 are functionally complete with runnable ingest/retrieve/generate/eval flows.
- Assumption: baseline metrics and known error modes already exist from Sprint 5.
- Risk: hardening changes can introduce hidden regressions in retrieval/generation behavior.
- Risk: poor observability can mask runtime failures during demos.
- Risk: inconsistent CLI/API contracts can reduce usability and reviewer confidence.
- Risk: portfolio docs may over-claim if limitations are not explicitly documented.

## Proposed File Structure Additions (on top of previous sprints)

```text
doc-grounded-rag/
  src/
    rag/
      app/
        cli.py
        api.py
        health.py
      observability/
        metrics.py
        tracing.py
        events.py
      reliability/
        retries.py
        timeouts.py
        circuit_breaker.py
        fallback.py
      security/
        input_validation.py
        file_safety.py
      ops/
        runbook_checks.py
  scripts/
    run_demo.sh
    run_eval_baseline.sh
  tests/
    test_cli_contract.py
    test_api_contract.py
    test_reliability_retries.py
    test_timeout_handling.py
    test_health_checks.py
    test_observability_events.py
  docs/
    operations-runbook.md
    demo-guide.md
    architecture-case-study.md
    limitations-and-roadmap.md
  artifacts/
    demo/
      .gitkeep
    reports/
      .gitkeep
```

## Ticket Backlog (Task-by-Task)

### S6-01 - Define hardening acceptance criteria and SLO-like targets

- Type: `architecture`
- Dependencies: Sprint 5 metrics and reports
- Tasks:
  - define reliability targets (pipeline success rate, timeout budget, max failure rate)
  - define performance targets (p50/p95 latency for query and eval workflows)
  - define observability minimums (required logs/events per stage)
- Definition of Done:
  - acceptance criteria documented and versioned
  - each target maps to measurable signals in code/tests
  - non-goals are explicitly listed to prevent scope creep

### S6-02 - Harden configuration and runtime safety

- Type: `infra`
- Dependencies: S6-01
- Tasks:
  - enforce strict config validation at startup
  - add environment profiles (`dev`, `test`, `demo`) with safe defaults
  - add startup diagnostics for missing resources/models/indexes
- Definition of Done:
  - startup fails fast with actionable errors on bad config
  - profile selection is explicit and logged
  - config contract tests cover missing/invalid values

### S6-03 - Implement retries, timeouts, and fallback policies

- Type: `backend`
- Dependencies: S6-01
- Tasks:
  - implement stage-specific timeout policies (embed, retrieve, rerank, generate)
  - implement bounded retries with backoff for transient failures
  - define safe fallback behaviors for non-critical stage failures
- Definition of Done:
  - transient failure paths recover predictably in tests
  - permanent failures fail fast without infinite retry loops
  - fallback usage is explicit in response metadata and logs

### S6-04 - Add health checks and operational readiness probes

- Type: `backend`
- Dependencies: S6-02, S6-03
- Tasks:
  - implement health checks for index availability, model readiness, and storage access
  - provide CLI/API health endpoint/command
  - add preflight checks before running batch jobs and demos
- Definition of Done:
  - health check returns structured status with component breakdown
  - preflight blocks execution when critical dependencies are unavailable
  - tests cover healthy, degraded, and failed states

### S6-05 - Standardize CLI/API contracts for usability

- Type: `backend`
- Dependencies: S6-02
- Tasks:
  - finalize consistent input/output contracts for CLI commands and optional API endpoints
  - standardize error codes/messages and exit codes
  - add machine-readable output mode (JSON) for automation
- Definition of Done:
  - command and API responses are stable and documented
  - contract tests validate success and failure shapes
  - outputs include run IDs and provenance metadata where relevant

### S6-06 - Implement observability baseline (logs, metrics, events)

- Type: `infra`
- Dependencies: S6-01, S6-05
- Tasks:
  - emit structured lifecycle events for all major pipeline stages
  - add key counters/timers (queries, abstentions, failures, latencies)
  - include correlation/run IDs across ingest, query, and eval flows
- Definition of Done:
  - every end-to-end run can be traced via a single run ID
  - critical failures include actionable context in logs
  - tests validate presence of required observability fields

### S6-07 - Build a release gate from regression tests

- Type: `testing`
- Dependencies: S6-03, S6-04, S6-05, S6-06
- Tasks:
  - map existing tests to failures at the ingest, index, retrieval, generation, and evaluation boundaries
  - compose lint, types, behavioral tests, and the existing pinned evaluation comparison into one command, running each check once
  - ensure deterministic test fixtures for reproducibility
  - apply the GitHub Actions event policy above and update the README to match
- Definition of Done:
  - one command validates release readiness locally
  - gate fails on contract, reliability, or major metric regressions
  - a degraded fixture fails the gate and identifies the failing stage, query, or metric
  - verify from Actions history that a normal `dev` push, PR to `main`, and
    merge runs one full matrix for the final PR revision, with all required
    checks reported before merge

### S6-08 - Create demo workflow and reproducible artifacts

- Type: `docs`
- Dependencies: S6-07
- Tasks:
  - create scripted demo flow (`scripts/run_demo.sh`) with expected outputs
  - generate sample artifacts (query results, citations, eval summary)
  - add troubleshooting steps for common demo failures
- Definition of Done:
  - demo can be run in a clean environment with documented steps
  - demo artifacts are reproducible and aligned with current code
  - no manual hidden steps required

### S6-09 - Write portfolio-grade engineering case study

- Type: `docs`
- Dependencies: S6-08
- Tasks:
  - write `docs/architecture-case-study.md` covering problem, architecture, tradeoffs, metrics, and lessons
  - include before/after metric progression from Sprint 3-5
  - explicitly document failures and how they were resolved
- Definition of Done:
  - document is technically accurate and evidence-backed
  - claims are tied to concrete metrics/reports
  - a reviewer can understand engineering depth without reading all code

### S6-10 - Finalize limitations, roadmap, and handoff package

- Type: `docs`
- Dependencies: S6-09
- Tasks:
  - write `docs/limitations-and-roadmap.md` with prioritized next steps
  - add `docs/operations-runbook.md` for day-2 operations and incident response basics
  - update `README.md` with quickstart, demo, and evaluation entry points
- Definition of Done:
  - limitations are honest and specific (not generic disclaimers)
  - roadmap items are scoped and tied to observed error taxonomy
  - handoff docs are complete for new contributors/interview reviewers

## Execution Order

1. S6-01
2. S6-02
3. S6-03 + S6-04 (parallel after S6-02)
4. S6-05
5. S6-06
6. S6-07
7. S6-08
8. S6-09
9. S6-10

## Sprint 6 Exit Criteria

- System has explicit reliability controls (timeouts, retries, fallbacks) with tests.
- Health checks and observability allow fast diagnosis of runtime failures.
- CLI/API interfaces are stable, documented, and automation-friendly.
- The release gate detects documented failure cases before demos or sharing.
- Portfolio package clearly demonstrates engineering rigor, tradeoffs, and measurable outcomes.

## Suggested Ticket Template

```md
Title: [S6-XX] <short task title>

Context
- Why this task exists
- Which module(s) it affects

Implementation Notes
- Files to create/update
- Key design constraints

Definition of Done
- [ ] DoD item 1
- [ ] DoD item 2
- [ ] DoD item 3

Validation
- Commands run:
  - `make lint`
  - `make test`
  - `<release gate command>`
  - `<demo command>`
```
