# Sprint 3 FMLA validation, 2026-11-29

Issue #43 remains open. Hybrid retrieval retained less labeled evidence than dense retrieval at the candidate cutoff.

Codex adapted ten questions from the [Department of Labor FMLA FAQ](https://www.dol.gov/agencies/whd/fmla/faq/) and checked the labels against the March 2022 employee guide. Eight have supporting passages. Two ask for details the guide does not supply. The seven development questions covered eligibility and certification. All test topics were separate from those groups. The public FAQ supplied independent question topics. Wording, topic selection and relevance grades received agent review. The seven revised development decisions in the local lab also identify Codex as reviewer.

The eight-row development grid used the existing selection rule and the fixed 400 ms p95 budget. The selected row used 10 dense candidates, 5 keyword candidates, RRF constant 60, 10 rerank candidates and 5 final results. A repeat on development reproduced the rankings and metrics. Commit `d2675ba` froze the selection, corpus, labels, split and model configuration before the test run. [Frozen configuration](freeze.json)

| Gate | Test observation | Outcome |
| --- | --- | --- |
| Hybrid candidate recall matches or exceeds the best channel | Dense 0.7167, keyword 0.2750, hybrid 0.6958 | Failed |
| Reranking improves MRR or nDCG | MRR 0.7292 → 0.8125, nDCG 0.5724 → 0.7105 | Passed |
| No query failures | All four final modes completed all ten queries | Passed |
| Reranked p95 at most 400 ms | 237 ms on the local Windows host | Passed |

The wage question lost two of three labeled passages during fusion compared with dense retrieval. The designation-notice question gained one of two. The other six answerable questions had equal candidate recall. Ranking averages use the eight answerable queries. The report includes both no-answer queries and the retrieved passages for each. [Results and paired changes](results.json)

The next development experiment should examine which dense passages fall out of the fused candidate set when keyword results enter. Use development questions for that work. This test set has been scored and is now available for diagnosis only. Global retrieval defaults remain at 20/20/60/20/5.
