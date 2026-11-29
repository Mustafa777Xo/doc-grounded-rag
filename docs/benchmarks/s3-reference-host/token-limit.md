# A 96-token reranker on the Windows reference host

In the previous slow candidate trial, questions 17 and 18 took 504 and 501 ms. The reranking stage accounted for 448 and 462 ms respectively. Across 95 returned passages, the median query–passage pair had 85 tokens and the longest had 138. A long pair can increase the padding used to score its batch.

## Development protocol

Compare the full-union profile with a copy that changes only the cross-encoder limit from 512 to 96 tokens per pair. Both return full source text and use the same 10 dense candidates, 5 keyword candidates, models, index, query order, 19 development labels and strict offline settings. The 96-token limit can remove answer-bearing text from scoring, so inspect every lost top-five label and report the number of returned pairs truncated.

Use the existing Windows host declaration, 400 ms mixed p95 budget, five-second CPU start criterion and control/candidate/candidate/control order. Both candidate trials must meet the budget, succeed on every query and reproduce rankings. Require fused candidate recall at least as high as either channel, a ranking gain over hybrid, and no drop in mean recall@5, MRR or nDCG@5 relative to the 512-token full-union control. Review individual regressions before advancing a candidate. Use fresh held-out questions only after the development checks pass.

```sh
uv run --offline --locked --extra dev python scripts/compare_host_profiles.py compare --plan docs/benchmarks/s3-reference-host/windows-plan.json --control-profile configs/retrieval/fmla-full-union.env --candidate-profile configs/retrieval/fmla-full-union-96.env --output-dir data/eval/fmla-v2/reference-host-96
```
