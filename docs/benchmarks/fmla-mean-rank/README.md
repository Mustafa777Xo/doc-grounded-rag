# Equal-weight ranking on the FMLA development questions

Use the seven FMLA v2 development questions and the [full-union profile](../../../configs/retrieval/fmla-full-union.env). Both rerankers see the same pool of at most 15 passages from ten dense and five keyword hits. For each passage, take the arithmetic mean of its one-based hybrid rank and cross-encoder rank. Lower means rank first. Break ties by the original hybrid order and return five passages. Keep the current query wording, models, chunking and inference thread settings.

Run four serial, fresh-process trials in this order: original, mean, mean, original. Start each on the first five-second Windows CPU sample at or below 15%. Each trial follows the existing dense, keyword, hybrid, hybrid-rerank evaluation order. Include the first model load per mode and the final sort in per-query latency. Use the same host and run checks after the timed trials.

Compare hybrid alone, cross-encoder alone on the fused pool, and the mean of their ranks. Report top-five recall, precision, MRR and nDCG for the six answerable questions. Count failures and measure p95 over all seven, including the unanswered question. To consider fresh validation, require zero failures, a strict MRR or nDCG gain over hybrid, preservation of the current reranker's development recall, and p95 at or below 400 ms on both mean-rank trials. Also report the quality difference from the existing reranker. No tuning weights or tie breaks on these results.

To reproduce an individual trial, run the following command with a fresh output path. Substitute `original` for `mean` to measure the control.

```sh
uv run --offline --locked --extra dev --env-file configs/retrieval/fmla-full-union.env python scripts/compare_rank_blend.py --manifest data/eval/fmla-v2/dev-manifest.json --index data/eval/fmla-v2/retrieval.sqlite --collection fmla-v2 --ordering mean --output data/eval/fmla-v2/mean-rank-local.json
```

## Development result

| Ordering | Precision@5 | Recall@5 | MRR | nDCG@5 | Seven-query p95 per trial (ms) |
| --- | ---: | ---: | ---: | ---: | --- |
| Hybrid alone | 0.3000 | 0.9167 | 0.6944 | 0.7267 | 72.5, 65.5, 158.9, 103.7 |
| Current cross-encoder | 0.3333 | 1.0000 | 1.0000 | 0.9412 | 497.7, 440.5 |
| Equal-weight mean | 0.3000 | 0.9167 | 0.8333 | 0.8234 | 481.7, 430.6 |

All four trials completed. Each ordering reproduced its passage ranks and metrics on repeat. The quiet-start CPU samples were 10.8%, 13.7%, 10.2% and 8.7% in run order. These samples describe host load before launch. With seven requests per trial and two timings per reranker, the observed differences give little information about relative speed.

The mean improved MRR and nDCG over hybrid alone. On the missing-paperwork question (05), the current reranker put both supporting passages in the top five, at ranks 1 and 5. The blend returned one, at rank 2. On the payment question (06), the first supporting passage moved from rank 1 to rank 2. Both blend trials exceeded the 400 ms budget. The recall and latency gates failed, so the experiment ends on development data and #43 remains open. [Per-query rankings, metrics and timings](results.json)
