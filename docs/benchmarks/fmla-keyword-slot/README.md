# Keyword evidence in slot five

Use the frozen [19 development questions](../fmla-expanded-dev/worksheet.md), the existing full-union pool and the [cited continuation baseline](../fmla-sentence-context/README.md). After scoring the complete fused pool, inspect the candidates outside the cross-encoder's first five. If any has keyword rank 1 or 2, replace only the fifth result with the best keyword rank among those missing. Keep the first four in order. Assemble the usual cited continuations after selection.

Compare every gained and displaced passage, including on the two questions with no gold evidence. Report precision, recall, MRR and nDCG on the 17 answerable questions. Verify question 12's employment-actions passage and question 15's joined, cited sentence separately. Advance to fresh validation only if top-five recall strictly increases, MRR and nDCG are at least the current reranker's, all queries succeed and mixed reranked p95 is at most 400 ms in both trials.

Use two serial offline runs in fresh processes, default inference threads, and the same 5-second host CPU start threshold of 15%. Include first model use and evidence assembly in per-query latency. With the [baseline files staged](../fmla-expanded-dev/README.md#reproduction), run each trial with a new output path.

```sh
uv run --offline --locked --extra dev --env-file configs/retrieval/fmla-full-union.env python scripts/evaluate_sentence_context.py --keyword-slot --manifest data/eval/fmla-v2/expanded-baseline/expanded-manifest.json --index data/eval/fmla-v2/retrieval.sqlite --collection fmla-v2 --output data/eval/fmla-v2/keyword-slot-local.json
```

## Development result

The rule improved recall@5 from 0.9118 to 0.9412, MRR from 0.9118 to 0.9235 and nDCG@5 from 0.8673 to 0.8761. Precision@5 was 0.2706 for both orderings. One relevant passage entered and one left; the macro recall gain reflects the different number of relevant passages per question. Both trials completed all four modes for 19 questions. Reranked p95 was 214.7 and 236.8 ms.

Eleven questions changed at rank five. On 12, the second keyword hit brought the sole relevant passage from seventh to fifth. On 05, an eligibility passage displaced one of two grade-3 certification passages, cutting recall for that question in half. The other nine substitutions exchanged unlabeled passages, including both missing-detail questions. Question 15 retained its original, PDF-verified citation spans and complete sentence. Mean visible excerpt coverage was 97.1%, with complete context on 16 of 17 answerable questions. [Every added and displaced passage](dev-results.json)

The candidate met the predeclared development thresholds and advanced to a single agent-reviewed [fresh validation](validation.md).
