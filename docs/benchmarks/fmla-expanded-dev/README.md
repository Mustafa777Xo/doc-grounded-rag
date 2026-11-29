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
