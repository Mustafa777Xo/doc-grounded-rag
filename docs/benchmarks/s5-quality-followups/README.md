# Grounded-answer quality follow-ups

On 2026-11-30, the local Qwen pipeline answered all 12 unambiguous questions
on the synthetic benefits development split with their labeled evidence,
requested clarification on two questions, and abstained on both out-of-scope
questions. The source labels, retrieval settings, model file, and fixed
evaluation seed match the original baseline. The experiment used development
questions throughout. [Original Sprint 5 assessment](../s5-benefits-dev/README.md)

| Measure | Original | Updated |
| --- | ---: | ---: |
| False abstentions on the 12 unambiguous questions | 7 | 0 |
| Off-label published claims | 1 | 0 |
| Correct abstentions on two out-of-scope questions | 2 | 2 |
| Citation coverage and sentence support | 1.000 each | 1.000 each |
| Reference token F1 | 0.243 | 0.606 |
| Evidence completeness across 14 evidence-labeled questions | 0.321 | 0.857 |
| Retrieval MRR | 1.000 | 1.000 |

**Withheld answers.** The first packed passage contained the source excerpt
in each of seven cases. The original proposals for benefits-03, -06, -07
and -09 mixed topics or paraphrased the source. The model abstained on -05,
-08 and -10. An instruction-only experiment increased total false abstentions
from eight to twelve. Selecting sentence IDs across all passages also answered
both out-of-scope questions incorrectly. The accepted change selects an exact
quote from the leading passage, checks its relevance separately, and validates
it against the full context. The report shows the recovered answers for all
seven IDs. [Per-question results](report.md) and [issue #47](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/47).

**Wrong source.** For benefits-02 the original model selected the enrollment
deadline from c4. The updated answer uses c1 and gives the 60-day eligibility
waiting period and the 30-hour weekly schedule. A regression test compares
the two source choices independently of sentence support. [Issue #48](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/48)

**Ambiguity.** Benefits-13 needs the applicable deadline before a duration
can be given. The labeled alternatives are enrollment, reimbursement,
appeal, and PTO carryover. The new response asks “Which deadline do you mean?”
Benefits-14 needs the leave type, since PTO and sick days have different
carryover rules. It now asks “Do you mean PTO or sick days?” Both remain
abstentions under the original aggregate definition and have their own
clarification outcome in the updated report. [Issue #49](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/49)

The original run was `65135c63bdbf49fe8ac83355767745b1`. The updated run
`4681014b281e4e26912059f2c6a48e2f` passed the original regression gate.
Future comparisons also gate ordinary false abstentions and off-label claims.
[Updated baseline](../../../configs/evaluation/benefits-qwen-dev-quality.baseline.json)
