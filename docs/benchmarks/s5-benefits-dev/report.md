# Evaluation 65135c63bdbf49fe8ac83355767745b1

fictional-benefits-queries.v1 · dev · hybrid_rerank

## Metrics

| Metric | Value |
| --- | ---: |
| citation_coverage | 1.0000 |
| faithfulness | 1.0000 |
| unsupported_claim_rate | 0.0000 |
| proposed_unsupported_rate | 0.4000 |
| abstention_rate | 0.6250 |
| false_abstentions | 8.0000 |
| correct_abstentions | 2.0000 |
| false_answers | 0.0000 |
| pipeline_errors | 0.0000 |
| reference_f1 | 0.2431 |
| evidence_completeness | 0.3214 |
| precision_at_k | 0.2429 |
| precision_at_k_sd | 0.1116 |
| recall_at_k | 0.9821 |
| recall_at_k_sd | 0.0644 |
| mrr | 1.0000 |
| mrr_sd | 0.0000 |
| ndcg_at_k | 0.9880 |
| ndcg_at_k_sd | 0.0433 |

## Priority investigations

- Compare the raw model claim with the labeled excerpt. generation_miss (4) · benefits-03, benefits-06, benefits-07, benefits-09
- Review abstentions with evidence. insufficient_evidence_false_negative (3) · benefits-05, benefits-08, benefits-10
- Source-review which interpretations need clarification. ambiguous (2) · benefits-13, benefits-14

## Questions

| Question | Expected | Observed | Finding |
| --- | --- | --- | --- |
| benefits-01 · What is the minimum weekly schedule for employee medical eligibility? | At least 30 scheduled hours per week for regular employees. | Regular employees scheduled for at least 30 hours per week qualify for medical coverage after 60 consecutive days of employment. | Passed proxy checks |
| benefits-02 · I just started as a regular employee. How long until I can get medical coverage? | After 60 consecutive days, provided the regular employee works at least 30 hours per week. | Newly eligible employees must enroll within 30 calendar days of becoming eligible. | citation_miss: A published claim lacks a valid, labeled source. |
| benefits-03 · What does QLE mean, and how long does it let me enroll? | Qualifying life event; enrollment is open for 30 days from the event date. | The generated claims could not be verified against their passages. Try naming the policy or asking about one condition. | generation_miss: The sentence-support check flagged a claim. |
| benefits-04 · When must a newly eligible employee sign up for coverage? | Within 30 calendar days of becoming eligible. | Newly eligible employees must enroll within 30 calendar days of becoming eligible. | Passed proxy checks |
| benefits-05 · Which documents accompany a medical claim, including the EOB? | An itemized receipt and an explanation of benefits (EOB). | The passages do not establish an answer. Try naming the policy or asking about one condition. | insufficient_evidence_false_negative: The model abstained with labeled evidence in context. |
| benefits-06 · How many days after treatment can I submit a reimbursement claim? | Within 45 calendar days of the service date. | The generated claims could not be verified against their passages. Try naming the policy or asking about one condition. | generation_miss: The sentence-support check flagged a claim. |
| benefits-07 · What is the deadline to appeal a denied medical claim? | Within 20 calendar days of the denial notice. | The generated claims could not be verified against their passages. Try naming the policy or asking about one condition. | generation_miss: The sentence-support check flagged a claim. |
| benefits-08 · My medical reimbursement was rejected. Who can reconsider it and what should I send? | Send the denial notice and supporting records to the Benefits Review Team using the appeals form. | The passages do not establish an answer. Try naming the policy or asking about one condition. | insufficient_evidence_false_negative: The model abstained with labeled evidence in context. |
| benefits-09 · How much PTO does a full-time employee earn annually? | 18 days per calendar year, prorated in the first year. | The generated claims could not be verified against their passages. Try naming the policy or asking about one condition. | generation_miss: The sentence-support check flagged a claim. |
| benefits-10 · How many PTO days roll over, and when do they expire? | Up to five days; they must be used by March 31. | The passages do not establish an answer. Try naming the policy or asking about one condition. | insufficient_evidence_false_negative: The model abstained with labeled evidence in context. |
| benefits-11 · How many paid sick days are provided each year? | Eight paid sick days per calendar year for full-time employees. | Full-time employees receive eight paid sick days each calendar year. | Passed proxy checks |
| benefits-12 · How often can I get a routine teeth cleaning through the plan? | Two routine cleanings per calendar year with an in-network provider. | The dental plan covers two routine cleanings per calendar year. | Passed proxy checks |
| benefits-13 · What is the deadline? | Clarify which deadline: enrollment, medical claim, appeal, or carried-over PTO. The reference dates and durations differ. | The passages do not establish an answer. Try naming the policy or asking about one condition. | ambiguous: The reference expects clarification. Review interpretations. |
| benefits-14 · Can I carry unused leave into next year? | Clarify the leave type: up to five PTO days carry to March 31, but sick days do not carry over. | Up to five unused PTO days may carry into the next year and must be used by March 31. | ambiguous: The reference expects clarification. Review interpretations. |
| benefits-15 · What is the annual dental spending cap? | The provided policy does not specify an annual dental spending cap. | The passages do not establish an answer. Try naming the policy or asking about one condition. | Passed proxy checks |
| benefits-16 · Which gym offers an employee discount? | The provided policy contains no gym discount information. | The passages do not establish an answer. Try naming the policy or asking about one condition. | Passed proxy checks |
