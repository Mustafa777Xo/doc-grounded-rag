# Evaluation 4681014b281e4e26912059f2c6a48e2f

fictional-benefits-queries.v1 · dev · hybrid_rerank

## Metrics

| Metric | Value |
| --- | ---: |
| off_label_claims | 0.0000 |
| ordinary_answerable_questions | 12.0000 |
| ordinary_false_abstentions | 0.0000 |
| ambiguous_questions | 2.0000 |
| ambiguous_supported_alternatives | 0.0000 |
| ambiguous_partial_alternatives | 0.0000 |
| ambiguous_no_supported_alternative | 0.0000 |
| ambiguous_abstentions_for_review | 0.0000 |
| ambiguous_clarifications_requested | 2.0000 |
| ambiguous_pipeline_errors | 0.0000 |
| citation_coverage | 1.0000 |
| faithfulness | 1.0000 |
| unsupported_claim_rate | 0.0000 |
| proposed_unsupported_rate | 0.2222 |
| abstention_rate | 0.2500 |
| false_abstentions | 2.0000 |
| correct_abstentions | 2.0000 |
| false_answers | 0.0000 |
| pipeline_errors | 0.0000 |
| reference_f1 | 0.6061 |
| evidence_completeness | 0.8571 |
| precision_at_k | 0.2429 |
| precision_at_k_sd | 0.1116 |
| recall_at_k | 0.9821 |
| recall_at_k_sd | 0.0644 |
| mrr | 1.0000 |
| mrr_sd | 0.0000 |
| ndcg_at_k | 0.9880 |
| ndcg_at_k_sd | 0.0433 |

## Priority investigations

- Source-review which interpretations need clarification. ambiguous (2) · benefits-13, benefits-14

## Questions

| Question | Expected | Observed | Finding |
| --- | --- | --- | --- |
| benefits-01 · What is the minimum weekly schedule for employee medical eligibility? | At least 30 scheduled hours per week for regular employees. | Regular employees scheduled for at least 30 hours per week qualify for medical coverage after 60 consecutive days of employment. | Passed proxy checks |
| benefits-02 · I just started as a regular employee. How long until I can get medical coverage? | After 60 consecutive days, provided the regular employee works at least 30 hours per week. | Regular employees scheduled for at least 30 hours per week qualify for medical coverage after 60 consecutive days of employment. | Passed proxy checks |
| benefits-03 · What does QLE mean, and how long does it let me enroll? | Qualifying life event; enrollment is open for 30 days from the event date. | A qualifying life event (QLE), such as marriage or birth, opens a separate 30-day enrollment window from the event date. | Passed proxy checks |
| benefits-04 · When must a newly eligible employee sign up for coverage? | Within 30 calendar days of becoming eligible. | Newly eligible employees must enroll within 30 calendar days of becoming eligible. | Passed proxy checks |
| benefits-05 · Which documents accompany a medical claim, including the EOB? | An itemized receipt and an explanation of benefits (EOB). | Attach an itemized receipt and an explanation of benefits (EOB) to each claim. | Passed proxy checks |
| benefits-06 · How many days after treatment can I submit a reimbursement claim? | Within 45 calendar days of the service date. | Medical reimbursement claims must be submitted within 45 calendar days of the service date. | Passed proxy checks |
| benefits-07 · What is the deadline to appeal a denied medical claim? | Within 20 calendar days of the denial notice. | Employees may appeal a denied medical claim within 20 calendar days of the denial notice. | Passed proxy checks |
| benefits-08 · My medical reimbursement was rejected. Who can reconsider it and what should I send? | Send the denial notice and supporting records to the Benefits Review Team using the appeals form. | Send the denial notice and supporting records to the Benefits Review Team through the appeals form. | Passed proxy checks |
| benefits-09 · How much PTO does a full-time employee earn annually? | 18 days per calendar year, prorated in the first year. | Paid time off (PTO) provides 18 days per calendar year for full-time employees, prorated in the first year. | Passed proxy checks |
| benefits-10 · How many PTO days roll over, and when do they expire? | Up to five days; they must be used by March 31. | Up to five unused PTO days may carry into the next year and must be used by March 31. | Passed proxy checks |
| benefits-11 · How many paid sick days are provided each year? | Eight paid sick days per calendar year for full-time employees. | Full-time employees receive eight paid sick days each calendar year. | Passed proxy checks |
| benefits-12 · How often can I get a routine teeth cleaning through the plan? | Two routine cleanings per calendar year with an in-network provider. | The dental plan covers two routine cleanings per calendar year. | Passed proxy checks |
| benefits-13 · What is the deadline? | Clarify which deadline: enrollment, medical claim, appeal, or carried-over PTO. The reference dates and durations differ. | Which deadline do you mean? | ambiguous: The reference expects clarification. Review interpretations. (clarification_requested) |
| benefits-14 · Can I carry unused leave into next year? | Clarify the leave type: up to five PTO days carry to March 31, but sick days do not carry over. | Do you mean PTO or sick days? | ambiguous: The reference expects clarification. Review interpretations. (clarification_requested) |
| benefits-15 · What is the annual dental spending cap? | The provided policy does not specify an annual dental spending cap. | The passages do not establish an answer. Try naming the policy or asking about one condition. | Passed proxy checks |
| benefits-16 · Which gym offers an employee discount? | The provided policy contains no gym discount information. | The passages do not establish an answer. Try naming the policy or asking about one condition. | Passed proxy checks |
