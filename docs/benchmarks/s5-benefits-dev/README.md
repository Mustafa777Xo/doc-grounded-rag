# Sprint 5 evaluation sign-off

Completed on 2026-11-30 with the owner's authorization for an agent assessment.
The benchmark, report, regression checks and playground met the sprint exit
criteria. Answer quality on the fictional benefits corpus remains mixed.
[Per-question report](report.md)

## Controlled replay

The first controlled run was `65135c63bdbf49fe8ac83355767745b1`. The repeat
was `721d9b256e654a898ad7e24fb0750d2b`. All aggregate metrics and all 16
per-question report records matched. The CLI comparison returned exit code 0.
This sprint evaluated the development split. The 12 test questions had already
been exposed in earlier work. The evaluated implementation and baseline are in
commit `684eef8`. [Pinned live baseline](../../../configs/evaluation/benefits-qwen-dev.baseline.json)

| Input | Recorded setting |
| --- | --- |
| Dataset | `fictional-benefits-queries.v1`, 14 questions with evidence and two out of scope |
| Retrieval | All four modes on the same benefits-v1 index. Generation used hybrid plus reranking. Metric cutoff 5. |
| Index SHA-256 | `dd11b079bf5ac9f05d21570c7ce8308372bc68316f43d26cfd3008499f97d6e6` |
| Application source SHA-256 | `6776f372d390810539bb154c37b24939e2ae083e7b87f534f2d3662462c3c746` |
| Host | Windows 11 AMD64, Python 3.12.13, CPU llama.cpp `b12857-2f94007cc` |
| Generator | Qwen2.5-1.5B-Instruct Q4_K_M, 4096-token context. GGUF SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` |
| Evaluation request | Temperature 0, seed 42, prompt-cache reuse disabled after exploratory runs differed by one false abstention |

## Findings and decisions

The follow-up evaluation records the fixes and subsequent results for all
three findings. [Issue closure evidence](../s5-quality-followups/README.md)

The reranked result placed a labeled passage first on all 14 questions with
evidence. Mean recall at 5 was 0.9821. The generator answered six of those
questions and abstained on eight. Both out-of-scope questions correctly
abstained. No query had a pipeline error.

1. Inspect withholding first. Four questions triggered the sentence-support
   guardrail and three elicited model abstentions despite labeled evidence in
   context. The eighth abstention involved an ambiguous question. [Issue #47](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/47)
2. Check answer relevance independently of source validity. All published claims
   had a valid citation and passed the sentence-support check, yet benefits-02
   cited the enrollment deadline when the question asked about the eligibility
   waiting period. [Issue #48](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/48)
3. Review clarification behavior on benefits-13 and benefits-14. One answer
   was withheld and the other assumed a leave type. [Issue #49](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/49)

## Playground assessment

Codex recorded a **mixed** verdict after running a live eligibility query in
Chromium against the benefits index and the local model. The saved playground
run is `b2670b86361c465d9caa87c8bbbf948a` and the agent assessment is
`1abd5ee59f8b43738f1969950fd52b2d`.

| Scenario | Observed |
| --- | --- |
| Live answer | The eligibility answer included the 30-hour minimum. |
| Controlled comparison, 1360 × 900 | Both runs displayed eight false abstentions and the regression checks passed. |
| Flagged-only keyboard inspection | Enter opened benefits-02 and exposed the expected waiting period, the observed enrollment deadline and the citation diagnosis. |
| Regression, 390 × 844 | Comparing the repeat with exploratory run `aafe24454a204c65806d6f22254edd83` flagged the change from seven to eight false abstentions and the drop in evidence completeness. The viewport had no horizontal overflow. |
| Empty collection | A temporary local lab displayed the CLI instruction and disabled the run selector. |

The locked Python check passed with 569 tests and two opt-in skips. Both local
model tests passed separately. Lint, formatting, types, the no-op pipeline,
the retrieval smoke, the production frontend build and ten Chromium tests
passed. CI uses a separately pinned deterministic provider. The live benchmark
is available for local model comparisons. [Reproduction and gate instructions](../../evaluation-and-error-analysis.md)
