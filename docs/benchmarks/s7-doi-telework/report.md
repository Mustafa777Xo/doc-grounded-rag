# Evaluation 8d429e903bf2464e96294c5fe457402b

doi-telework-queries.v1 · test · hybrid_rerank

## Metrics

| Metric | Value |
| --- | ---: |
| off_label_claims | 1.0000 |
| ordinary_answerable_questions | 22.0000 |
| ordinary_false_abstentions | 8.0000 |
| ambiguous_questions | 4.0000 |
| ambiguous_supported_alternatives | 0.0000 |
| ambiguous_partial_alternatives | 1.0000 |
| ambiguous_no_supported_alternative | 1.0000 |
| ambiguous_abstentions_for_review | 2.0000 |
| ambiguous_clarifications_requested | 0.0000 |
| ambiguous_pipeline_errors | 0.0000 |
| citation_coverage | 1.0000 |
| faithfulness | 1.0000 |
| unsupported_claim_rate | 0.0000 |
| proposed_unsupported_rate | 0.6098 |
| abstention_rate | 0.4667 |
| false_abstentions | 10.0000 |
| correct_abstentions | 4.0000 |
| false_answers | 0.0000 |
| pipeline_errors | 1.0000 |
| reference_f1 | 0.2149 |
| evidence_completeness | 0.2596 |
| precision_at_k | 0.2692 |
| precision_at_k_sd | 0.1233 |
| recall_at_k | 0.8654 |
| recall_at_k_sd | 0.2616 |
| mrr | 0.8365 |
| mrr_sd | 0.2854 |
| ndcg_at_k | 0.7705 |
| ndcg_at_k_sd | 0.2941 |

## By category

| Category | Questions | Recall@k | MRR | Reference F1 | False abstentions | Correct abstentions | False answers | Clarifications | Pipeline errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| acronym | 4 | 0.875 | 0.75 | 0.1321 | 3 | 0 | 0 | 0 | 0 |
| ambiguous | 4 | 0.625 | 0.625 | 0.1061 | 2 | 0 | 0 | 0 | 0 |
| exact_term | 6 | 1 | 0.8333 | 0.2199 | 2 | 0 | 0 | 0 | 1 |
| exception | 6 | 1 | 1 | 0.2914 | 1 | 0 | 0 | 0 | 0 |
| no_answer | 4 | N/A | N/A | N/A | 0 | 4 | 0 | 0 | 0 |
| semantic | 6 | 0.75 | 0.875 | 0.2611 | 2 | 0 | 0 | 0 | 0 |

## Priority investigations

- Compare the raw model claim with the labeled excerpt. generation_miss (13) · telework-04, telework-07, telework-08, telework-09, telework-10, telework-11, telework-13, telework-14, telework-15, telework-17, telework-20, telework-21, telework-22
- Source-review which interpretations need clarification. ambiguous (3) · telework-23, telework-24, telework-25
- Review abstentions with evidence. insufficient_evidence_false_negative (2) · telework-01, telework-18

## Questions

| Question | Expected | Observed | Finding |
| --- | --- | --- | --- |
| telework-01 · What is the form number of the DOI Telework Agreement? | Form DI-3457. Bureaus and Offices may not alter, supplement or modify it. | The passages do not establish an answer. Try naming the policy or asking about one condition. | insufficient_evidence_false_negative: The model abstained with labeled evidence in context. |
| telework-02 · Which training course must employees complete before they telework? | “Telework Fundamentals – Employee Training”, a one-time requirement; previous “Telework 101 for Employees” or equivalent training also counts. | Invalid claims.0.citation_ids: Field required | citation_miss: reply_validation: Invalid claims.0.citation_ids: Field required |
| telework-03 · Within how many business days should a supervisor complete the telework agreement form? | Supervisors should strive to complete it within ten (10) business days of receipt from the employee. | Supervisors should strive to complete the telework agreement form within ten (10) business days of receipt from employee. | Passed proxy checks |
| telework-04 · How much advance notice must management give before an on-site inspection of a telework site? | At least 24 hours; inspections are by appointment during the teleworker’s normal tour of duty. | The generated claims could not be verified against their passages. Try naming the policy or asking about one condition. | generation_miss: The sentence-support check flagged a claim. |
| telework-05 · Which earlier personnel bulletin does PB 25-01 supersede? | PB 21-07, Telework Program, dated July 23, 2021 (and the existing policy in 370 DM 226 until the DM is changed). | 1 March 4, 2025 PERSONNEL BULLETIN NO: 25-01 SUBJECT: Telework Policy 1. | citation_miss: A published claim lacks a valid, labeled source. |
| telework-06 · In which system must accidents and on-the-job injuries at a telework site be reported? | The Safety Management Information System. | Accidents and on-the-job injuries must be reported using the Safety Management Information System to enable Bureau/Office Safety Managers to track and report incidents. | Passed proxy checks |
| telework-07 · Will the Department pay for my home internet and electricity if I work from home? | No. The Department assumes no responsibility for home costs, including utilities and internet access; employees provide internet service and utilities at their own expense. | The Department assumes no responsibility for any costs associated with the employee's home residence, including home maintenance, insurance, furniture, utilities, internet access, and telecommunication costs. | generation_miss: A labeled excerpt is missing. Review possible paraphrases. |
| telework-08 · Can employees still work from home on a fixed weekly schedule? | Generally no. Core (scheduled) telework was removed except in very limited circumstances related to an approved accommodation or other approved exemption; situational/ad-hoc telework is generally the only type permitted. | The generated claims could not be verified against their passages. Try naming the policy or asking about one condition. | generation_miss: The sentence-support check flagged a claim. |
| telework-09 · How often does my supervisor have to re-approve my telework agreement? | Every year: the supervisor and teleworker review it annually, on or before the one-year anniversary of the original approval; missing recertification may end the agreement. | The annual review and recertification should occur on or before the one-year anniversary date that the telework agreement was originally approved. | generation_miss: A labeled excerpt is missing. Review possible paraphrases. |
| telework-10 · If I get hurt in my home office while working, could workers' compensation cover it? | Possibly. Teleworkers may be covered by the Federal Employees’ Compensation Act for injuries sustained while conducting official business at the approved alternative worksite; they must tell their supervisor as early as possible. | The generated claims could not be verified against their passages. Try naming the policy or asking about one condition. | generation_miss: The sentence-support check flagged a claim. |
| telework-11 · Can my manager take away my telework arrangement whenever they want? | Yes, management may deny or terminate an agreement at any time, but the decision must rest on mission-related reasons and be documented in writing on the DI-3457 with a copy to the employee. | Denial or Termination of Telework Arrangement by Management. | generation_miss: A labeled excerpt is missing. Review possible paraphrases. |
| telework-12 · Who should I contact with questions about this telework policy? | Your Bureau/Office Telework Coordinator and/or Servicing Human Resources Office (SHRO). | Any Department employee or employee representative seeking further information concerning this policy may contact their Bureau/Office Telework Coordinator and/or SHRO. | Passed proxy checks |
| telework-13 · What does SHRO stand for, and what must it ensure about vacancy announcements? | Servicing Human Resources Office; it ensures vacancy announcements and position descriptions accurately state whether a position is suitable for telework. | The generated claims could not be verified against their passages. Try naming the policy or asking about one condition. | generation_miss: The sentence-support check flagged a claim. |
| telework-14 · What is GFE, and how must teleworkers handle it? | Government furnished equipment; teleworkers must properly protect and secure it and sensitive information in transit and at the alternative worksite. | The generated claims could not be verified against their passages. Try naming the policy or asking about one condition. | generation_miss: The sentence-support check flagged a claim. |
| telework-15 · What is a COOP plan, and how does it affect the telework policy? | A continuity of operations plan; while the Department operates under a COOP plan, that plan supersedes the Departmental Telework Policy. | The generated claims could not be verified against their passages. Try naming the policy or asking about one condition. | generation_miss: The sentence-support check flagged a claim. |
| telework-16 · Does the telework policy cover SES, SL and ST employees? | Yes. It applies to all DOI employees, including Senior Executives (SES), Senior Level (SL) and Senior Technical (ST) positions. | DOI employees, including those in supervisory positions, Senior Executives (SES), Senior Level (SL), and Senior Technical (ST) positions, and supersedes any other Departmental or Bureau/Office policies or procedures that conflict with this policy. | Passed proxy checks |
| telework-17 · Can I look after my young child while I telework? | No, employees cannot personally care for a dependent while teleworking. A caregiver in the home is allowed, and a dependent who does not need constant supervision (e.g., an older child) may be present, provided neither disrupts the employee's work. | Dependent Care. | generation_miss: A labeled excerpt is missing. Review possible paraphrases. |
| telework-18 · If I was disciplined for being absent without permission for more than five days, can I ever telework again? | It depends on the record: with a non-permanent record (e.g., reprimand) the prohibition lasts until the document is removed; with a permanent record (e.g., a suspension) it is permanent. | The passages do not establish an answer. Try naming the policy or asking about one condition. | insufficient_evidence_false_negative: The model abstained with labeled evidence in context. |
| telework-19 · How long does an official disciplinary action for ordinary misconduct keep me from teleworking? | Up to two years from the effective date of the action. When the employee becomes eligible, the supervisor, after consulting the SHRO, may allow telework or continue the ineligibility until a future date. | Disciplined employees may remain ineligible to telework for a maximum of two years from the effective date of the official disciplinary action. | Passed proxy checks |
| telework-20 · My performance was rated below Fully Successful. Can I still ask to telework? | Not while ineligible: a rating or written notice below Fully Successful makes an employee ineligible. If formally notified that performance has improved to Fully Successful, the employee may request situational telework case by case. | On a case-by-case basis, employees who are formally notified during the performance year that their performance has improved to the Fully Successful level may request situational/ad-hoc telework by submitting a telework agreement to their supervisor for review and approval. | generation_miss: A labeled excerpt is missing. Review possible paraphrases. |
| telework-21 · If my office closes for a snowstorm and I can't telework, what happens to my time? | It depends on why. If the employee failed to prepare for reasonably anticipated conditions, they must use paid leave, paid time off or leave without pay. If emergency conditions (e.g., power loss, damage, evacuation) prevent safe telework, the supervisor may grant weather and safety leave. | In the event the official worksite is closed due to an inclement weather event or other emergency condition (e.g., building fire, pandemic), telework-ready employees must telework each regularly scheduled workday during the emergency situation, as instructed. | generation_miss: A labeled excerpt is missing. Review possible paraphrases. |
| telework-22 · Can someone whose position is not normally suitable for telework ever telework? | Yes, portions of the work may be teleworked on a situational basis if the supervisor deems it in the agency's best interest. The policy does not apply to employees whose duties require daily handling of secure materials or on-site activity every workday. | Wh en an employee's position is determined not normally suitable for telework, there may be circumstances or portions of the employee's work (e.g., reading and analyzing documents and preparing reports or other types of correspondence, non- classified assignments) that may be considered for telework on a situational basis if the supervisor deems it to be in the best interest of the agency. | generation_miss: A labeled excerpt is missing. Review possible paraphrases. |
| telework-23 · How long does the telework ineligibility last? | Clarify which ineligibility: ordinary misconduct lasts up to two years; discipline for more than 5 days AWOL or prohibited computer use lasts until a non-permanent record is removed or is permanent for permanent records. | continue periods of telework ineligibility until a future date; b. | ambiguous: The reference expects clarification. Review interpretations. (no_supported_alternative) |
| telework-24 · How much notice is required? | Clarify which notice: on-site inspections need at least 24 hours; an employee ending an agreement gives proper written notice; management ending one strives to give as much advance notice as reasonably possible; for unscheduled telework the employee notifies the supervisor of the intent to telework. | 10 give as much advance notice as reasonably possible. | ambiguous: The reference expects clarification. Review interpretations. (partial_alternatives) |
| telework-25 · Which telework course do I need to take? | Clarify the role: employees take “Telework Fundamentals – Employee Training” and supervisors take “Telework Fundamentals – Manager Training”. | The passages do not establish an answer. Try naming the policy or asking about one condition. | ambiguous: The reference expects clarification. Review interpretations. (abstained_for_review) |
| telework-26 · Who has to approve my telework? | Clarify the arrangement: situational telework needs the supervisor's advance approval for each instance; telework as a reasonable accommodation requires approval by second-level management officials. | The generated claims could not be verified against their passages. Try naming the policy or asking about one condition. | retrieval_miss: No labeled chunk reached the final retrieval result. (abstained_for_review) |
| telework-27 · Can I telework from another country? | The policy does not address teleworking from outside the United States. | The passages do not establish an answer. Try naming the policy or asking about one condition. | Passed proxy checks |
| telework-28 · What mileage rate is reimbursed for driving to the office on a telework day? | The policy does not specify any mileage reimbursement. | The passages do not establish an answer. Try naming the policy or asking about one condition. | Passed proxy checks |
| telework-29 · Which VPN software must teleworkers install? | The policy does not name any VPN software; it assigns IT guidance to the Office of the Chief Information Officer. | The generated claims could not be verified against their passages. Try naming the policy or asking about one condition. | Passed proxy checks |
| telework-30 · What is the deadline for filing a grievance over a telework denial? | The policy does not state a grievance deadline; it refers to the Administrative Grievance Procedures or negotiated grievance procedures. | The generated claims could not be verified against their passages. Try naming the policy or asking about one condition. | Passed proxy checks |
