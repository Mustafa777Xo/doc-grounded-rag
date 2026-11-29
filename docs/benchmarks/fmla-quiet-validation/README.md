# Sprint 3 holdout review

Review these ten proposed questions against the [employee guide PDF](../../../data/pdfs/fmla-employee-guide.pdf). Page numbers count from the PDF cover as page 1. For each row, check whether the answer is accurate and complete, whether another passage also answers it, and whether the wording has already been tested. For 09 and 10, check whether the requested detail appears anywhere in the guide. The indicated pages are starting points for that check.

Codex drafted the questions from the indexed source passages. Independent review is pending. Please record corrections by row number, or confirm all ten after checking them. Keep these questions out of the playground until the official run.

| ID | Question | Proposed answer from the guide | PDF page |
| --- | --- | --- | ---: |
| 01 | What kind of hospital stay does the guide list as a common example of a serious health condition? | An overnight stay in a hospital or another medical care facility. | 6 |
| 02 | If an illness keeps me out of work without a hospital stay, how long must the incapacity last in the guide’s example, and what follow-up does it require? | More than three consecutive days plus ongoing medical treatment. The guide gives multiple appointments or one appointment followed by care such as prescription medication as examples. | 6 |
| 03 | Which pregnancy-related absences does the guide give as examples before the baby is born? | Prenatal medical appointments, incapacity due to morning sickness, and medically required bed rest. | 6 |
| 04 | My doctor says I can come back sooner than we thought. Who do I need to tell? | Tell your employer that your need for leave has changed. | 10 |
| 05 | What are the four ways the guide says a workplace can measure the year for counting leave? | A calendar year, a year starting with the first use of leave, a fixed year such as an anniversary year, or a rolling year measured backward from the date leave is used. | 10 |
| 06 | I teach at a local school. In what two situations does the guide flag special leave rules for educators? | Generally when intermittent leave is needed or leave falls near the end of a school term. | 16 |
| 07 | Where does the guide direct me online to find FMLA posters and forms? | The Wage and Hour Division FMLA website at dol.gov/agencies/whd/fmla. | 18 |
| 08 | When explaining my need for time off to my employer, do I have to name my diagnosis? | No. Give enough information to indicate that the leave is for an FMLA-protected condition. | 9 |
| 09 | Exactly how many days apart does the guide say my employer must schedule status updates while I am away? | The guide allows periodic updates but gives no fixed interval in days. | 10 |
| 10 | Which languages are the downloadable FMLA posters available in, according to this guide? | The guide lists posters as an online resource but provides no list of poster languages. | 18 |

The [query records](review-queries.jsonl) include the existing seven development questions followed by ten new test questions. They identify the exact passages, excerpts, and relevance grades. For 06, the passage introducing the teacher rules supplies context (grade 1) and the following passage gives the two situations (grade 3).

## One-time run after review

Record the reviewer’s decision and freeze the accepted labels, corpus, index and [full-union profile](../../../configs/retrieval/fmla-full-union.env) in Git before scoring. Use the same Windows host, cached models and default inference threads as the [development control](../fmla-union-validation/dev-quiet-start.json). Start on the first five-second host CPU sample at or below 15% with other project checks paused. Record that sample and include first model use per mode in the measured latency.

Use all ten questions once for the four-mode final comparison. Preserve failures, no-answer cases and per-query timings. Compute candidate recall at the channel and fusion budgets separately from the final top five. Keep the existing gates: hybrid candidate recall at least as high as the better single channel, a strict reranking gain over hybrid in MRR or nDCG, zero query failures and hybrid-rerank p95 at or below 400 ms. A failed run remains part of the record.
