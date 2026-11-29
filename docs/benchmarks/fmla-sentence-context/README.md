# Same-page sentence continuations

This development experiment uses the [frozen 19 questions](../fmla-expanded-dev/worksheet.md), their existing labels, and the [full-union profile](../../../configs/retrieval/fmla-full-union.env). The current reranker returns five ranked passages. Each passage can carry one preceding excerpt as additional context for the reader.

Attach the final unfinished sentence or list item from the immediately preceding chunk only if the two chunks share a document, file and page, their offsets are separated by one character, and the anchor starts with a lowercase letter. Skip predecessors ending in sentence punctuation, a colon or a semicolon. Start after the last sentence boundary, bullet, numbered item marker or blank line. Skip fragments longer than 256 characters. Preserve the exact source text and half-open page offsets for each span under its own chunk ID.

Run two fresh offline processes serially on the same Windows host. Start each after a five-second host CPU sample at or below 15%. Use the standard four-mode order and default CPU threads. Measure the full reranked request including first model use and evidence assembly. Report the one-time fragment lookup setup separately. Use the 400 ms mixed p95 budget.

Compare the five ranked IDs and their official metrics to the frozen baseline. For reader-visible evidence coverage, count a labeled excerpt only when its exact text appears in a returned span from its labeled chunk. Deduplicate hits within each question. Report mean coverage over the 17 answerable questions, questions with all labeled excerpts, additional text supplied, and results for 12 and 15. Validate each span and its offsets against the frozen corpus. The two missing-detail questions count toward timing and failures.

With the [baseline files staged](../fmla-expanded-dev/README.md#reproduction), run one trial from the repository root using a new output path:

```sh
uv run --offline --locked --extra dev --env-file configs/retrieval/fmla-full-union.env python scripts/evaluate_sentence_context.py --manifest data/eval/fmla-v2/expanded-baseline/expanded-manifest.json --index data/eval/fmla-v2/retrieval.sqlite --collection fmla-v2 --output data/eval/fmla-v2/sentence-context-local.json
```
