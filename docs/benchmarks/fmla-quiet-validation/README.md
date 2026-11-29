# Sprint 3 holdout review

Codex checked all ten questions against the complete March 2022 [employee guide](../../../data/pdfs/fmla-employee-guide.pdf) before running retrieval. Page numbers count from the PDF cover. The guide supports eight answers. It specifies neither a fixed status-update interval nor a list of poster languages.

The owner requested a Codex review and authorized one scored run with agent-reviewed labels. Codex also authored the questions. This records a source check by the author; independent human review remains outstanding.

| ID | Question | Reviewed answer from the guide | PDF page |
| --- | --- | --- | ---: |
| 01 | What kind of hospital stay does the guide list as a common example of a serious health condition? | An overnight stay in a hospital or another medical care facility. | 6 |
| 02 | In the guide’s example of an illness requiring ongoing treatment, how many consecutive days must it keep me from working, and what treatment counts? | More than three consecutive days plus ongoing medical treatment. The guide gives multiple appointments or one appointment followed by care such as prescription medication as examples. | 6 |
| 03 | Which pregnancy-related absences does the guide give as examples before the baby is born? | Prenatal medical appointments, incapacity due to morning sickness, and medically required bed rest. | 6 |
| 04 | My doctor says I can come back sooner than we thought. Who do I need to tell? | Tell your employer that your need for leave has changed. | 10 |
| 05 | What are the four ways the guide says a workplace can measure the year for counting leave? | A calendar year, a year starting with the first use of leave, a fixed year such as an anniversary year, or a rolling year measured backward from the date leave is used. | 10 |
| 06 | I teach for a local education agency. In what two situations does the guide flag special leave rules for educators? | Generally when intermittent leave is needed or leave falls near the end of a school term. | 16 |
| 07 | Where does the guide direct me online to find FMLA posters and forms? | The Wage and Hour Division FMLA website at dol.gov/agencies/whd/fmla. | 18 |
| 08 | When explaining my need for time off to my employer, do I have to name my diagnosis? | No. Give enough information to indicate that the leave is for an FMLA-protected condition. | 9 |
| 09 | If my employer asks for status updates while I am away, what exact interval in days does the guide specify? | An employer may ask for periodic updates. The guide gives no fixed interval in days. | 10 |
| 10 | Which languages does the guide list for the FMLA posters available online? | The guide lists posters as an online resource but provides no list of poster languages. | 18 |

The [query records](review-queries.jsonl) include the existing seven development questions followed by ten new test questions. They identify the exact passages, excerpts, and relevance grades. For 06, the passage introducing the teacher rules supplies context (grade 1) and the following passage gives the two situations (grade 3). For 05, the preceding passage identifies the year as the employer’s leave-accounting period (grade 1). The following passage lists all four methods (grade 3). For 08, only the paragraph explicitly addressing disclosure answers the diagnosis question.

## One-time run after review

The [reviewed manifest](review-manifest.json) pins the corpus and query fingerprints. Use the settings and logical index in the [full-union freeze](../fmla-union-validation/freeze.json) at commit `01fffc8`. The local SQLite file SHA-256 before scoring was `9b5e43ea7f96b21bbc70dff51e332d05d18d8d58b4e06581e4af39fde748574e`. Use the same Windows host, cached models and default inference threads as the [development control](../fmla-union-validation/dev-quiet-start.json). Start on the first five-second host CPU sample at or below 15% with other project checks paused. Record that sample and include first model use per mode in the measured latency.

Use all ten questions once for the four-mode final comparison. Preserve failures, no-answer cases and per-query timings. Compute candidate recall at the channel and fusion budgets separately from the final top five. Keep the existing gates: hybrid candidate recall at least as high as the better single channel, a strict reranking gain over hybrid in MRR or nDCG, zero query failures and hybrid-rerank p95 at or below 400 ms. A failed run remains part of the record.

## Scored result

The one-time test used labels frozen at `b37e6a4`. CPU use was 11.5% in the five seconds before launch, and PyTorch used the host default of 10 inference threads. All ten questions completed in all four final modes and all three candidate comparisons. Ranking averages cover the eight answerable questions. The two questions with missing details completed and carry no ranking score.

| Check | Observation | Result |
| --- | --- | --- |
| Candidate recall | Dense 0.8750, keyword 0.7500, hybrid 0.9375. Hybrid retained the complete union on all ten questions. | Pass |
| Reranking quality at five | MRR fell from 0.8750 to 0.8542 and nDCG fell from 0.8862 to 0.8486. | Fail |
| Query failures | Zero across both comparisons. | Pass |
| Reranked p95 | 402.1 ms against the 400 ms budget. The first request took 584.1 ms and the remaining nine took 156.0–179.6 ms. | Fail |

The pregnancy passage moved from first to third on question 03. The passage listing the four leave-year methods moved from first to second on 05. Reranking improved the first relevant rank on 04 and 06. Issue #43 remains open. These questions are now exposed and may be used for diagnosis. [Per-query rankings, timings and fingerprints](results.json)
