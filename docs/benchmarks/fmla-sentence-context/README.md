# Same-page sentence continuations

This development experiment uses the [frozen 19 questions](../fmla-expanded-dev/worksheet.md), their existing labels, and the [full-union profile](../../../configs/retrieval/fmla-full-union.env). The current reranker returns five ranked passages. Each passage can carry one preceding excerpt as additional context for the reader.

Attach the final unfinished sentence or list item from the immediately preceding chunk only if the two chunks share a document, file and page, their offsets are separated by one character, and the anchor starts with a lowercase letter. Skip predecessors ending in sentence punctuation, a colon or a semicolon. Start after the last sentence boundary, bullet, numbered item marker or blank line. Skip fragments longer than 256 characters. Preserve the exact source text and half-open page offsets for each span under its own chunk ID.

Run two fresh offline processes serially on the same Windows host. Start each after a five-second host CPU sample at or below 15%. Use the standard four-mode order and default CPU threads. Measure the full reranked request including first model use and evidence assembly. Report the one-time fragment lookup setup separately. Use the 400 ms mixed p95 budget.

Compare the five ranked IDs and their official metrics to the frozen baseline. For reader-visible evidence coverage, count a labeled excerpt only when its exact text appears in a returned span from its labeled chunk. Deduplicate hits within each question. Report mean coverage over the 17 answerable questions, questions with all labeled excerpts, additional text supplied, and results for 12 and 15. Validate each span and its offsets against the frozen corpus. The two missing-detail questions count toward timing and failures.

With the [baseline files staged](../fmla-expanded-dev/README.md#reproduction), run one trial from the repository root using a new output path:

```sh
uv run --offline --locked --extra dev --env-file configs/retrieval/fmla-full-union.env python scripts/evaluate_sentence_context.py --manifest data/eval/fmla-v2/expanded-baseline/expanded-manifest.json --index data/eval/fmla-v2/retrieval.sqlite --collection fmla-v2 --output data/eval/fmla-v2/sentence-context-local.json
```

## Development results

The rule recovered both labeled excerpts on question 15. The rank-2 anchor begins with “schedule”; its attached 27 characters complete the clause about the same general work schedule and the same or a nearby location. The prefix comes from chunk index 69 at page offsets [698, 725), and the anchor from chunk index 70 at [726, 942). Both refer to PDF viewer page 16 (stored page 15). The joined clause matches the source PDF. [Cited spans and per-query findings](results.json)

| Measure | Five reranked passages | With cited continuations |
| --- | ---: | ---: |
| Mean fraction of labeled excerpts visible, 17 answerable questions | 91.2% | 94.1% |
| Questions with every labeled excerpt visible | 15/17 | 16/17 |
| Top-five retrieval recall | 91.2% | 91.2% |
| Top-five MRR / nDCG | 0.912 / 0.867 | 0.912 / 0.867 |

All 19 query rankings and official metrics for all four modes matched the frozen baseline in both trials. The two missing-detail cases had zero labeled excerpts and were excluded from coverage averages. All 76 query/mode combinations completed per trial.

The 82-chunk corpus had five eligible boundaries. Four excerpts were attached across three questions, totaling 168 added characters per trial. Question 08 repeated context already present in its five anchors. Question 12 received an unrelated return-to-work fragment. Its employment-actions evidence ranked seventh in the baseline diagnostic, beyond the cutoff. Question 15 also received that unrelated fragment alongside the useful schedule prefix. Coverage counts only exact labeled text from the correct source chunk.

| Trial | CPU before start | First reranked request | Later median | Later p95 | All 19 p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 13.9% | 294.5 ms | 159.0 ms | 187.6 ms | 202.4 ms |
| 2 | 8.2% | 266.9 ms | 163.4 ms | 178.3 ms | 189.0 ms |

The lookup took 0.16 and 0.14 ms to build. Both end-to-end p95 measurements met the 400 ms budget. Timing variation across processes precludes a speedup claim. The observed gain concerns reader-visible evidence in a development experiment. The local lab and production retrieval still use the existing path. Issue #43 remains open, with the self-contained passage demotion on question 12 a separate ranking problem.
