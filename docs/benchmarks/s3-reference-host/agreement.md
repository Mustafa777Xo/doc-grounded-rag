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
