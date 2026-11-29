# Keep the passage ranked first by both retrieval channels

Replay both recorded 96-token development runs over the same 19 FMLA questions. When dense and keyword retrieval choose the same first passage, move it to first place in the cross-encoder ordering. Keep the order of all other passages and return five. When the channels disagree or one is empty, use the original cross-encoder order.

The 15-place fused pool accommodates all ten dense and five keyword candidates. Its shared first passage can therefore be promoted even if it fell outside the reranker's top five. The saved top five plus the shared ID suffice to reconstruct the new top five exactly.

Use the existing quality gates: preserve mean recall@5, MRR and nDCG@5 relative to the 96-token control, and improve MRR or nDCG over hybrid. Inspect individual changes. Only advance to fresh-process timing if the quality gates pass and development shows a ranking change worth validating. A replay measures ordering only. A fresh holdout requires two candidate timing passes under the existing 400 ms budget on the Windows reference host.

## Development result

Across 19 questions, six had a shared first passage. The rule changed question 15, promoting the passage about schedule and work location over an introduction to reinstatement. On 17 answerable questions mean recall@5 stayed at 0.912, MRR increased from 0.912 to 0.941 and nDCG@5 from 0.870 to 0.883. Every live top five matched the replay. The two control runs measured 188.1 and 191.4 ms p95. The candidate measured 204.2 and 192.7 ms. All 304 query/mode evaluations succeeded. [Development rankings](agreement-results.json)

## Held-out protocol

Use the [agreement profile](../../../configs/retrieval/fmla-shared-first-96.env) from `1721e71`, the same host and the [frozen agent-reviewed labels](agreement-holdout-manifest.json). Eight questions have labeled evidence and two request details absent from the guide. Topics overlap earlier experiments. Run each of the four modes once. Record the full scored pool during the reranking pass so the original cross-encoder ordering can be recovered without a second inference. Include this collection in latency.

Apply the existing held-out gates: fused candidate recall at least as high as either individual channel, strict improvement over hybrid in MRR or nDCG, zero failures, and mixed reranked p95 at or below 400 ms. Inspect the agreement rule's effect on each changed query against the same scores and review lost evidence before promotion.

```sh
uv run --offline --locked --extra dev python scripts/compare_host_profiles.py compare --plan docs/benchmarks/s3-reference-host/windows-plan.json --control-profile configs/retrieval/fmla-full-union-96.env --candidate-profile configs/retrieval/fmla-shared-first-96.env --output-dir data/eval/fmla-v2/reference-host-agreement
uv run --offline --locked --extra dev python scripts/validate_host_profile.py --development data/eval/fmla-v2/reference-host-agreement/summary.json --manifest docs/benchmarks/s3-reference-host/agreement-holdout-manifest.json --output-dir data/eval/fmla-v2/reference-host-agreement-test
```

## Held-out result and manual sign-off

All 40 query/mode evaluations completed on the reference host. Reranked p95 was **235.1 ms** against the 400 ms budget. Host CPU was 13.7% immediately before the run. Mean fused candidate recall was 1.000, matching dense retrieval and exceeding keyword retrieval (0.917).

| Ordering | Precision@5 | Recall@5 | MRR | nDCG@5 |
| --- | ---: | ---: | ---: | ---: |
| Hybrid | 0.250 | 0.958 | 0.792 | 0.819 |
| Cross-encoder with shared first | 0.275 | 1.000 | 0.875 | 0.878 |

The plain cross-encoder produced the same top five as the agreement profile on every fresh question. Dense and keyword retrieval agreed four times, and the cross-encoder already placed that passage first each time. On question 05, the second labeled passage about the eligibility deadline ranked lower than under hybrid, reducing nDCG for that query. All supporting passages appeared in the final five on all eight answerable questions. The two unsupported questions count toward failures and timing.

On the previously exposed 96-token holdout, applying the frozen rule to the archived outputs fixes the first result for the worksite and bonding-placement questions. The vacation question still ranks the optional-use passage first. This replay explains the earlier failures. The fresh single-pass run supplies the sign-off measurements. [Ranks, control comparison and gates](agreement-holdout-results.json)

Use the [FMLA profile](../../../configs/retrieval/fmla-shared-first-96.env) for manual sign-off. Its measured settings meet the local #43 gates on this corpus. Application-wide defaults require evidence across additional corpora. Local measurements include the working tree's existing alias and chunking changes; the report records its source fingerprint.

In the local lab, select `fmla-dev-15`, run all four methods and inspect the first reranked passage on PDF viewer page 16. Verify the schedule and nearby-location wording against the PDF, then save an assessment with the run. On `agree-test-05`, check the prose and flowchart supporting the five-business-day deadline. The human assessment and remote CI for the integrated revision remain Sprint 3 sign-off steps.
