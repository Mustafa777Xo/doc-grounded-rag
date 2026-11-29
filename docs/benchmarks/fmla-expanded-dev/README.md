# Expanded FMLA development baseline

The [worksheet](worksheet.md) contains 19 development questions over the existing 82 passages. The original seven remain first. Twelve additions cover lists, exceptions, information split between passages and a missing detail. Two questions across the full set have no answer in the guide. The [manifest](expanded-manifest.json) pins the corpus and labels. The previously scored test sets are excluded.

## Baseline protocol

Use the existing [full-union profile](../../../configs/retrieval/fmla-full-union.env) and the pinned FMLA v2 index. Run two fresh processes serially on Windows with cached offline models, default inference threads and no parallel project checks. Start each after a five-second host CPU sample at or below 15%. Use the normal dense, keyword, hybrid and hybrid-rerank order. Evaluate the existing cross-encoder and the hybrid control at five results.

Report precision, recall, MRR and nDCG for the 17 answerable questions, and separately for the 11 answerable additions. Count failures across all 19. Report the first query per mode, later-request median and p95, and the official mixed p95 over all 19 against 400 ms. The lower proportion of first requests in this expanded set changes the p95 comparison with the seven-question baseline. Inspect rank movement of labeled evidence and whether it depends on nearby text.

## Reproduction

From the repo root, stage the two versioned label files beside a copy of the existing chunks. The local model cache and FMLA v2 index are prerequisites.

```sh
uv run --offline --locked python -c "from pathlib import Path; from shutil import copyfile; src=Path('docs/benchmarks/fmla-expanded-dev'); base=Path('data/eval/fmla-v2'); dst=base/'expanded-baseline'; dst.mkdir(exist_ok=True); copyfile(base/'chunks.jsonl', dst/'chunks.jsonl'); copyfile(src/'expanded-queries.jsonl', dst/'expanded-queries.jsonl'); copyfile(src/'expanded-manifest.json', dst/'expanded-manifest.json')"
uv run --offline --locked --extra dev --env-file configs/retrieval/fmla-full-union.env python scripts/compare_rank_blend.py --manifest data/eval/fmla-v2/expanded-baseline/expanded-manifest.json --index data/eval/fmla-v2/retrieval.sqlite --collection fmla-v2 --ordering original --output data/eval/fmla-v2/expanded-baseline/replay.json
```

For a repeat, choose a new output file and launch a fresh process. The staged manifest also works with the local lab server’s `--manifest` option and the same index, collection and profile.

## Baseline results

Both offline trials completed all 19 questions in all four modes and reproduced the same passage order and scores. The original seven also reproduced their previous baseline rankings. The two questions with missing details are included in latency and failure counts. Ranking metrics use answerable questions only.

| Questions | Method | Precision@5 | Recall@5 | MRR | nDCG@5 |
| --- | --- | ---: | ---: | ---: | ---: |
| All 17 answerable | Hybrid | 0.259 | 0.912 | 0.750 | 0.742 |
| All 17 answerable | Hybrid + current reranker | 0.271 | 0.912 | 0.912 | 0.867 |
| 11 answerable additions | Hybrid | 0.236 | 0.909 | 0.780 | 0.751 |
| 11 answerable additions | Hybrid + current reranker | 0.236 | 0.864 | 0.864 | 0.827 |

| Trial | Method | First request | Later median | Later p95 | Official p95, all 19 |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | Hybrid | 72.7 ms | 19.6 ms | 37.9 ms | 50.7 ms |
| 1 | Hybrid + current reranker | 333.0 ms | 180.1 ms | 214.2 ms | 242.4 ms |
| 2 | Hybrid | 123.2 ms | 18.7 ms | 42.1 ms | 57.2 ms |
| 2 | Hybrid + current reranker | 280.7 ms | 156.2 ms | 182.7 ms | 194.8 ms |

Both mixed reranked p95 measurements were within 400 ms. CPU measured 14.9% and 14.6% immediately before launch. A seven-question p95 gives the slowest request 70% weight under the evaluator’s interpolation rule. With 19 questions it receives 10%. This change in sample size matters when comparing these timings to the earlier sprint results.

## What happened to the evidence

After the timed trials, a development-only diagnostic returned the full candidate pool for hybrid and reranked retrieval. Its first five results matched both official trials on every question. This located the losses before or after reranking.

- **08, chronic conditions.** Hybrid put the passage naming chronic conditions second and the adjacent passage giving the treatment frequency sixth. Reranking brought them to first and second. Both halves of the source sentence reached the reader.
- **12, employment decisions.** One sentence on PDF page 8 lists all three employment actions. Hybrid put it fourth and the cross-encoder moved it to seventh. Its top result discussed an employer deciding whether leave was protected. The answer passage stands on its own; the loss happened during reranking.
- **15, schedule and work location.** On PDF page 16 the first passage ends mid-sentence and the following passage completes the schedule and location requirement. The second passage moved from first to second. The first passage never entered the fused pool, so reranking alone could not recover the complete sentence.
- **16, key employees.** The definition and reinstatement caveat occupy adjacent passages. Both methods returned both in the first two positions, in reverse order. This provides a comparison case for any change to handling adjacent passages.

A focused next experiment is to supply a same-page sentence continuation when the matched passage starts mid-sentence. Evaluate whether it recovers the missing evidence on 15 while preserving passage citations and performance across the frozen set. Keep 12 as a separate check for reranker demotion. This baseline used development data only. Sprint 3 and issue #43 remain open. [Per-query ranks, full-pool positions, timings and fingerprints](results.json)
