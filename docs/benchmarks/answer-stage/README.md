# Answer stage: numbered sentences and a 4B model

Measured on 2026-12-27 on the unreleased `dev` tree (parent `c93bd14`), Apple
M2 with 8 GiB, llama.cpp `b12857-2f94007cc` with all layers on the GPU,
hybrid + reranker, k = 5. These are single runs. "Usable" is an agent reading of
each answer against its reference, not a human review.

- **Before:** `c93bd14` with Qwen2.5-1.5B-Instruct Q4_K_M.
- **After:** the model points at numbered source sentences and the application
  publishes them, with Qwen3-4B-Instruct-2507 Q4_K_M.
  [How it works](../../grounded-generation-and-citations.md#strict-grounding-and-interpretation)

Questions are about [IRS Publication 526](../../../tests/fixtures/evaluation/irs_p526_v1/README.md).
The `dev` split was read while changing the code. The check split was run once,
after the design was frozen.

| | Dev before | Dev after | Check before | Check after |
| --- | ---: | ---: | ---: | ---: |
| Usable answers to direct questions | 7 of 23 | 18 of 23 | 3 of 12 | 10 of 12 |
| Direct questions withheld | 13 | 3 | 7 | 0 |
| Vague questions asked back | 0 of 4 | 3 of 4 | 0 of 2 | 1 of 2 |
| **False answers to unanswerable questions** | 4 of 12 | 0 of 12 | **0 of 3** | **1 of 3** |
| Evidence completeness | 0.222 | 0.568 | 0.179 | 0.679 |
| Reference F1 | 0.164 | 0.305 | 0.147 | 0.406 |
| Median seconds per question | 10.2 | 26.2 | 9.9 | 24.2 |

The rule for this work was that a change adding false answers fails. Across
both splits false answers fell from 4 to 1, but **the check split gained one, so
the rule was not met there**. "What is the mileage rate for business driving?"
was answered with the 14-cent charity rate. Nothing was changed in response,
because tuning on that question would spend the check split.

The [benefits regression gate](../../../configs/evaluation/benefits-qwen-dev-quality.baseline.json)
passes with no regressions: 12 of 12 direct questions answered, both ambiguous
questions asked back, both unanswerable ones withheld.

## Still wrong

- A sentence cut at a chunk boundary cannot be quoted (dev 04 and 15).
- The passage with the answer was not retrieved (dev 06).
- The quote is true but does not answer the question (dev 14, check 05 and 09).
- Quotes keep PDF artifacts: a heading run into its sentence, split words.

## Model and speed

The new prompt needs the stronger model. With the 1.5B it withheld 19 of 23
direct dev questions. In trial replays with prompt caching a question
often took 6–14 s. The recorded runs disable caching and took about 25 s. Two questions on the CPU
alone took 48 and 65 s, the second with two model calls.

## Runs

Artifacts stay under ignored `eval/runs/`.

| Run | Code and model | Questions |
| --- | --- | --- |
| `954c6401550843fb81e976712cde3000` | After | benefits dev |
| `a9c8f826fa3844da974cdaca184a0215` | After | p526 dev |
| `8be92fc3537e4b9980fbeecce555d70e` | After | p526 check |
| `243d5aca4d2742fd926b84d8a70dadef` | Before | p526 dev |
| `f07d8a1e9f8445e2976dae71510ea79d` | Before | p526 check |
| `bfdb7bf8f00a4f8ba0481a2fae7948ee` | New code, 1.5B | p526 dev |

After these runs the default generation timeout changed from 60 to 180 s. The
dataset manifest's provenance note was also corrected, so its pin differs from
the one in the run artifacts (`fb25db53…`). Questions, labels and chunks are the
same.
