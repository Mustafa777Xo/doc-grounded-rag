# Equal-weight ranking on the FMLA development questions

Use the seven FMLA v2 development questions and the [full-union profile](../../../configs/retrieval/fmla-full-union.env). Both rerankers see the same pool of at most 15 passages from ten dense and five keyword hits. For each passage, take the arithmetic mean of its one-based hybrid rank and cross-encoder rank. Lower means rank first. Break ties by the original hybrid order and return five passages. Keep the current query wording, models, chunking and inference thread settings.

Run four serial, fresh-process trials in this order: original, mean, mean, original. Start each on the first five-second Windows CPU sample at or below 15%. Each trial follows the existing dense, keyword, hybrid, hybrid-rerank evaluation order. Include the first model load per mode and the final sort in per-query latency. Use the same host and run checks after the timed trials.

Compare hybrid alone, cross-encoder alone on the fused pool, and the mean of their ranks. Report top-five recall, precision, MRR and nDCG for the six answerable questions. Count failures and measure p95 over all seven, including the unanswered question. To consider fresh validation, require zero failures, a strict MRR or nDCG gain over hybrid, preservation of the current reranker's development recall, and p95 at or below 400 ms on both mean-rank trials. Also report the quality difference from the existing reranker. No tuning weights or tie breaks on these results.

To reproduce an individual trial, run the following command with a fresh output path. Substitute `original` for `mean` to measure the control.

```sh
uv run --offline --locked --extra dev --env-file configs/retrieval/fmla-full-union.env python scripts/compare_rank_blend.py --manifest data/eval/fmla-v2/dev-manifest.json --index data/eval/fmla-v2/retrieval.sqlite --collection fmla-v2 --ordering mean --output data/eval/fmla-v2/mean-rank-local.json
```
