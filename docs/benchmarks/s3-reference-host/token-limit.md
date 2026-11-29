# A 96-token reranker on the Windows reference host

In the previous slow candidate trial, questions 17 and 18 took 504 and 501 ms. The reranking stage accounted for 448 and 462 ms respectively. Across 95 returned passages, the median query–passage pair had 85 tokens and the longest had 138. A long pair can increase the padding used to score its batch.

## Development protocol

Compare the full-union profile with a copy that changes only the cross-encoder limit from 512 to 96 tokens per pair. Both return full source text and use the same 10 dense candidates, 5 keyword candidates, models, index, query order, 19 development labels and strict offline settings. The 96-token limit can remove answer-bearing text from scoring, so inspect every lost top-five label and report the number of returned pairs truncated.

Use the existing Windows host declaration, 400 ms mixed p95 budget, five-second CPU start criterion and control/candidate/candidate/control order. Both candidate trials must meet the budget, succeed on every query and reproduce rankings. Require fused candidate recall at least as high as either channel, a ranking gain over hybrid, and no drop in mean recall@5, MRR or nDCG@5 relative to the 512-token full-union control. Review individual regressions before advancing a candidate. Use fresh held-out questions only after the development checks pass.

```sh
uv run --offline --locked --extra dev python scripts/compare_host_profiles.py compare --plan docs/benchmarks/s3-reference-host/windows-plan.json --control-profile configs/retrieval/fmla-full-union.env --candidate-profile configs/retrieval/fmla-full-union-96.env --output-dir data/eval/fmla-v2/reference-host-96
```

## Development results

The 512-token control measured 497.7 and 198.0 ms p95. The 96-token candidate measured 200.4 and 163.3 ms p95. The separate control trace measured 529.0 ms p95, with reranking taking a median 90.3% of request time after the first query. Host timing varied substantially even within the same profile.

Both profiles returned the same labeled passages in their top five on all 19 questions. Recall@5 and MRR were both 0.912 for each profile. Mean nDCG@5 moved from 0.867 to 0.870 because the second relevant passage for question 01 rose from fourth to third. Shortening the scoring input truncated 26 of the candidate's 95 returned pairs. All development gates passed. [Stage traces, evidence ranks and repeat results](token-limit-results.json)

## Frozen held-out validation

Use the candidate fixed at `9d972d3`, the same laptop, 400 ms budget and first-use-inclusive timing. The [manifest](holdout-manifest.json) pins eight new answerable questions and two questions whose requested details are absent. Codex checked the labels and excerpts against the March 2022 PDF before scoring. The questions cover new facts in a familiar document. This is agent-reviewed validation.

Run the four retrieval modes once, with five results. Record the actual input pool to the production reranker on that pass. Compute mean recall of the dense, keyword and fused pools on the eight answerable queries using each passage's channel ranks. Require fused recall at least as high as either channel, strict improvement in MRR or nDCG over hybrid, zero failures and mixed reranked p95 of at most 400 ms across all ten. Inspect lost evidence before promotion. Record the result even if any gate fails.

```sh
uv run --offline --locked --extra dev python scripts/validate_host_profile.py --development data/eval/fmla-v2/reference-host-96/summary.json --manifest docs/benchmarks/s3-reference-host/holdout-manifest.json --output-dir data/eval/fmla-v2/reference-host-96-test
```

## Held-out result

The one-time run used the labels frozen at `9b58dd8` and started at 11.0% host CPU. All 40 query/mode combinations completed. Mixed reranked p95 was **394.2 ms** against 400 ms, including a first query of approximately 499 ms. Fused candidate recall was 0.958, matching dense and exceeding keyword (0.896).

| Ordering on eight answerable queries | Precision@5 | Recall@5 | MRR | nDCG@5 |
| --- | ---: | ---: | ---: | ---: |
| Hybrid | 0.300 | 0.896 | 1.000 | 0.984 |
| Hybrid and 96-token reranker | 0.275 | 0.854 | 0.813 | 0.838 |

Three first results displaced directly supporting passages. On question 01, a passage about choosing to use vacation time displaced the example of an employer requiring it. On question 02, the key-employee exception displaced the general worksite eligibility rule and the confirming flowchart fell outside the top five. On question 08, bonding deadlines displaced the passage naming adoption and foster care. The winning passages for questions 01 and 08 and the directly supporting passages they displaced all fit within 96 tokens. The single run does not establish whether the limit caused the losses. [Per-query ranks, metrics and timing](holdout-results.json)

The ranking gate failed. Keep the profile experimental and #43 open. Questions 02 and 08 both had the directly supporting passage ranked first by dense and keyword retrieval. A development comparison can test whether preserving that shared first choice helps while retaining reranking gains on queries where the channels disagree. Treat these ten held-out questions as exposed.
