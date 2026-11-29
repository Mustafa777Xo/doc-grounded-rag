# One-time keyword-slot validation

Codex wrote ten new questions and checked the reference answers against the entire March 2022 employee guide before scoring. The owner authorized agent-reviewed validation. Some topics were previously exercised, but the questions ask different facts. Eight have labeled evidence and two ask for details absent from the guide. The pages for those two identify the closest relevant material. [Reviewed labels and excerpts](validation-queries.jsonl) · [Dataset fingerprints](validation-manifest.json)

| ID | Question | Expected answer from this guide | PDF viewer page |
| --- | --- | --- | --- |
| 01 | How many weeks away from work does the guide say an eligible worker can take for their own serious illness, and over what period? | Up to 12 weeks in a 12-month period. | 6, 8 |
| 02 | If I married in one state and work in another, which state's recognition of my marriage does the guide use to define a spouse? | The state where the marriage took place. | 7 |
| 03 | Does the guide give a father the same right as a mother to take leave to bond with their child? | Yes. The guide gives men and women the same bonding right. | 7 |
| 04 | What other notice should arrive together with my eligibility notice? | The notice explaining FMLA rights and responsibilities. | 10, 12 |
| 05 | When my absence is designated as protected, what should the employer tell me about the size of the deduction from my leave balance? | If possible, how much leave will count against the entitlement. | 11 |
| 06 | Which three family relationships are named in the guide's general rule for caring for someone with a serious health condition? | Spouse, child and parent. | 3, 6 |
| 07 | What publication number should I look for to read the separate employee guide on military family leave? | WH1513. | 19 |
| 08 | About how large is the national network of Wage and Hour Division offices described in this booklet? | More than 200 offices. | 17 |
| 09 | Which marriage documents does the booklet say I must submit to prove a common-law marriage? | The guide mentions common-law marriage but gives no required documents for proving it. | 7 |
| 10 | What time does the nearest Wage and Hour Division office open on Saturdays, according to the booklet? | The booklet provides ways to find an office but no Saturday opening hours. | 17 |

Use the keyword rule fixed at `efe35a7`, the frozen full-union profile, and the same FMLA index (logical SHA-256 `010225370ae38bfb623b3c7f7d49238f76aa7366fe04bace0ce5a9545333d6c5`). Start once at the first five-second Windows CPU sample at or below 15%, offline with default CPU inference threads and first use included. Run the four modes serially, with five final passages. Retain the full cross-encoder pool from the same inference pass so the displaced results, original ordering and candidate recall can be checked without rescoring the test.

Apply the recorded Sprint 3 gates: hybrid candidate recall at least as high as either individual channel, a strict MRR or nDCG improvement over hybrid, no query failures and mixed reranked p95 at most 400 ms. Also compare the slot rule against the original cross-encoder on exactly these candidates, report precision/recall and both ranking metrics, and review any lost evidence before considering promotion. All ten questions count for failures and latency; ranking means cover eight answerable ones.

## Result

The single held-out pass used the reviewed labels frozen in `b928f9b` and started at 8.7% CPU. All 40 query/mode combinations completed. All ten fused pools retained the union of the dense and keyword candidates. On eight answerable questions, mean candidate recall was 0.8125 in each individual channel and 1.0000 in the fused pool.

| Final ordering | Precision@5 | Recall@5 | MRR | nDCG@5 |
| --- | ---: | ---: | ---: | ---: |
| Hybrid | 0.2250 | 0.8125 | 0.7750 | 0.7549 |
| Current cross-encoder, from the same scores | 0.2250 | 0.8125 | 0.8750 | 0.8647 |
| Cross-encoder with keyword slot five | 0.2250 | 0.8125 | 0.8750 | 0.8647 |

The rule changed six fifth-place results (01, 02, 03, 05, 07 and 09). All six swaps exchanged passages without a relevance label, including one no-answer case. The ranking gain over hybrid was already present in the original cross-encoder order.

Mixed reranked p95 was **415.8 ms**, above the 400 ms budget. The first reranked request took 526.7 ms and the following nine took 182.5–280.2 ms. The run measured the full query path with evidence assembly. These timings cannot attribute the overrun to the slot operation.

Candidate retention, ranking gain over hybrid, and zero failures passed. Latency failed. The rule stays experimental, the ten questions are exposed for diagnosis, and #43 remains open. [Per-query scores, candidate ranks, swaps and timing](validation-results.json)

The [reference-host protocol](../s3-reference-host/README.md) records which machine will decide the next latency gate and how to compare profiles on another developer machine.
