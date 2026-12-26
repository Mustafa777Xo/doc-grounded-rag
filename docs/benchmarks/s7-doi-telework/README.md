# Sprint 7 question review worksheet

Status: **accepted and frozen on 2026-12-26**. The owner accepted all 33
questions without changes in one decision. They are frozen by the dataset pin
[doi-telework-v1.pin.json](../../../configs/evaluation/doi-telework-v1.pin.json)
(manifest SHA-256 `14e371472a2dc67cb65aaa94f1e668b730ed7fa222c80b7a2e2f5554b701464d`).
No retrieval or generation had been run on them at the freeze. The single run
is recorded in [results.md](results.md). Under the
[generalization protocol](../../generalization-evaluation.md) a later edit
needs a new dataset version.

- Source: [DOI PB 25-01 Telework Policy](../../../tests/fixtures/evaluation/doi_telework_v1/README.md)
  (12 pages). Page numbers below are 1-based PDF pages; the JSON labels use
  0-based pages.
- Drafted from the extracted source text only by the assistant on 2026-12-05.
  Every evidence excerpt was checked to match exactly one chunk of the frozen
  65-chunk corpus, and the draft passes the dataset validator.
- Composition: 30 held-out questions (6 `exact_term`, 6 `semantic`,
  4 `acronym`, 6 `exception`, 4 `ambiguous`, 4 `no_answer`) and 3 development
  wiring checks that are never reported.
- Grades: 3 = states the answer, 2 = a required part or one alternative,
  1 = supporting context.
- Files: the frozen [questions.json](../../../tests/fixtures/evaluation/doi_telework_v1/questions.json)
  is the source of truth; [question-review.csv](question-review.csv) records
  the decision.

## Review record

The owner reviewed this worksheet and accepted every question on 2026-12-26.
The CSV names the owner as reviewer for all 33 rows with that single decision;
no per-question notes were given. An agent check is not a review.

Points where the drafting made a judgment call:

- `telework-19`: the source gives a two-year maximum but also lets supervisors
  continue ineligibility "until a future date"; the expected answer states both.
- `telework-21`: the leave sentence spans two chunks, so its evidence excerpt
  stops at "or leave"; the expected answer keeps the full rule.
- `telework-29` and `telework-30`: the document mentions related topics (IT
  guidance, grievance procedures) but not the specific fact asked.

## Questions

### Development wiring checks (not reported)

**telework-dev-01** · group `dev-managing-officer`  
Q: Who serves as the Department's Telework Managing Officer?  
Expected: The Deputy Chief Human Capital Officer.  
- PDF page 2, grade 3: “Serving as the Department’s Telework Managing Officer.”

**telework-dev-02** · group `dev-timesheets`  
Q: Do I need to record the hours I work from home on my timesheet?  
Expected: Yes. Teleworkers must accurately code their timesheets to reflect the hours teleworked.  
- PDF page 5, grade 3: “Accurately coding timesheets to reflect the hours teleworked.”

**telework-dev-03** · group `dev-parking`  
Q: What does the policy say about parking permits at the official worksite?  
Expected: The policy does not address parking permits.  
Evidence: none (the document should not answer this)


### Held-out: exact_term

**telework-01** · group `agreement-form`  
Q: What is the form number of the DOI Telework Agreement?  
Expected: Form DI-3457. Bureaus and Offices may not alter, supplement or modify it.  
- PDF page 2, grade 3: “Telework Agreement (Form DI-3457). A written agreement that outlines the terms and conditions for an employee authorized to telework”

**telework-02** · group `training`  
Q: Which training course must employees complete before they telework?  
Expected: “Telework Fundamentals – Employee Training”, a one-time requirement; previous “Telework 101 for Employees” or equivalent training also counts.  
- PDF page 8, grade 3: “Employees must complete the course titled “Telework Fundamentals – Employee Training,””
- PDF page 8, grade 1: “Telework 101 for Employees”

**telework-03** · group `agreement-timing`  
Q: Within how many business days should a supervisor complete the telework agreement form?  
Expected: Supervisors should strive to complete it within ten (10) business days of receipt from the employee.  
- PDF page 9, grade 3: “Supervisors should strive to complete the telework agreement form within ten (10) business days of receipt from employee.”

**telework-04** · group `inspection`  
Q: How much advance notice must management give before an on-site inspection of a telework site?  
Expected: At least 24 hours; inspections are by appointment during the teleworker’s normal tour of duty.  
- PDF page 10, grade 3: “Such inspections will be by appointment during the teleworker’s normal tour of duty and with advance notice of at least 24 hours.”

**telework-05** · group `superseded-policy`  
Q: Which earlier personnel bulletin does PB 25-01 supersede?  
Expected: PB 21-07, Telework Program, dated July 23, 2021 (and the existing policy in 370 DM 226 until the DM is changed).  
- PDF page 1, grade 3: “This PB supersedes PB 21-07, Telework Program, dated July 23, 2021”

**telework-06** · group `injury`  
Q: In which system must accidents and on-the-job injuries at a telework site be reported?  
Expected: The Safety Management Information System.  
- PDF page 11, grade 3: “Accidents and on-the-job injuries must be reported using the Safety Management Information System”


### Held-out: semantic

**telework-07** · group `home-costs`  
Q: Will the Department pay for my home internet and electricity if I work from home?  
Expected: No. The Department assumes no responsibility for home costs, including utilities and internet access; employees provide internet service and utilities at their own expense.  
- PDF page 6, grade 2: “Employees are expected to provide internet service and other general utility costs at their own expense.”
- PDF page 11, grade 3: “The Department assumes no responsibility for any costs associated with the employee's home residence”

**telework-08** · group `telework-types`  
Q: Can employees still work from home on a fixed weekly schedule?  
Expected: Generally no. Core (scheduled) telework was removed except in very limited circumstances related to an approved accommodation or other approved exemption; situational/ad-hoc telework is generally the only type permitted.  
- PDF page 1, grade 3: “This update removes core telework as an approved telework arrangement except in very limited circumstances related to an approved accommodation or other approved exemption.”
- PDF page 2, grade 2: “This arrangement is generally the only authorized telework flexibility permitted across the Department.”

**telework-09** · group `recertification`  
Q: How often does my supervisor have to re-approve my telework agreement?  
Expected: Every year: the supervisor and teleworker review it annually, on or before the one-year anniversary of the original approval; missing recertification may end the agreement.  
- PDF page 5, grade 2: “Reviewing and recertifying situational telework agreements annually”
- PDF page 9, grade 3: “elework agreements must be reviewed by the supervisor and teleworker on an annual basis to be revalidated, revised, or terminated as appropriate.”

**telework-10** · group `injury`  
Q: If I get hurt in my home office while working, could workers' compensation cover it?  
Expected: Possibly. Teleworkers may be covered by the Federal Employees’ Compensation Act for injuries sustained while conducting official business at the approved alternative worksite; they must tell their supervisor as early as possible.  
- PDF page 11, grade 3: “Employees’ Compensation Act for an on-the-job injury or occupational illness sustained while conducting official Government business at the approved alternative worksite.”

**telework-11** · group `termination`  
Q: Can my manager take away my telework arrangement whenever they want?  
Expected: Yes, management may deny or terminate an agreement at any time, but the decision must rest on mission-related reasons and be documented in writing on the DI-3457 with a copy to the employee.  
- PDF page 9, grade 3: “Management may deny or terminate a telework agreement at any time.”
- PDF page 9, grade 2: “the reasons for denial or termination will be documented in writing”

**telework-12** · group `inquiries`  
Q: Who should I contact with questions about this telework policy?  
Expected: Your Bureau/Office Telework Coordinator and/or Servicing Human Resources Office (SHRO).  
- PDF page 12, grade 3: “may contact their Bureau/Office Telework Coordinator and/or SHRO”


### Held-out: acronym

**telework-13** · group `shro`  
Q: What does SHRO stand for, and what must it ensure about vacancy announcements?  
Expected: Servicing Human Resources Office; it ensures vacancy announcements and position descriptions accurately state whether a position is suitable for telework.  
- PDF page 4, grade 3: “Ensuring vacancy announcements and position descriptions contain accurate information regarding the suitability of a position for telework.”

**telework-14** · group `gfe`  
Q: What is GFE, and how must teleworkers handle it?  
Expected: Government furnished equipment; teleworkers must properly protect and secure it and sensitive information in transit and at the alternative worksite.  
- PDF page 3, grade 2: “Government furnished equipment (GFE)”
- PDF page 6, grade 3: “Properly protecting and securing GFE and sensitive information”

**telework-15** · group `coop`  
Q: What is a COOP plan, and how does it affect the telework policy?  
Expected: A continuity of operations plan; while the Department operates under a COOP plan, that plan supersedes the Departmental Telework Policy.  
- PDF page 3, grade 1: “to include integrating telework into continuity of operations (COOP) plans”
- PDF page 12, grade 3: “that plan shall supersede the Departmental Telework Policy”

**telework-16** · group `coverage`  
Q: Does the telework policy cover SES, SL and ST employees?  
Expected: Yes. It applies to all DOI employees, including Senior Executives (SES), Senior Level (SL) and Senior Technical (ST) positions.  
- PDF page 1, grade 3: “Senior Executives (SES), Senior Level (SL), and Senior Technical (ST) positions”


### Held-out: exception

**telework-17** · group `dependent-care`  
Q: Can I look after my young child while I telework?  
Expected: No, employees cannot personally care for a dependent while teleworking. A caregiver in the home is allowed, and a dependent who does not need constant supervision (e.g., an older child) may be present, provided neither disrupts the employee's work.  
- PDF page 10, grade 3: “This does not preclude a teleworker from having a caregiver in the home who provides care to the dependent(s) while the employee teleworks, provided the arrangement does not disrupt the employee’s ability to telework effectively.”

**telework-18** · group `statutory-ineligibility`  
Q: If I was disciplined for being absent without permission for more than five days, can I ever telework again?  
Expected: It depends on the record: with a non-permanent record (e.g., reprimand) the prohibition lasts until the document is removed; with a permanent record (e.g., a suspension) it is permanent.  
- PDF page 7, grade 2: “the employee has been officially disciplined for being absent without permission for more than 5 days in any calendar year”
- PDF page 8, grade 3: “For non-permanent records (e.g., reprimand), the prohibition from telework exists until the document is removed. For permanent records (e.g., personnel actions documenting suspensions), the prohibition would be permanent”

**telework-19** · group `misconduct-ineligibility`  
Q: How long does an official disciplinary action for ordinary misconduct keep me from teleworking?  
Expected: Up to two years from the effective date of the action. When the employee becomes eligible, the supervisor, after consulting the SHRO, may allow telework or continue the ineligibility until a future date.  
- PDF page 7, grade 3: “Disciplined employees may remain ineligible to telework for a maximum of two years from the effective date of the official disciplinary action.”

**telework-20** · group `performance-ineligibility`  
Q: My performance was rated below Fully Successful. Can I still ask to telework?  
Expected: Not while ineligible: a rating or written notice below Fully Successful makes an employee ineligible. If formally notified that performance has improved to Fully Successful, the employee may request situational telework case by case.  
- PDF page 8, grade 2: “They have received less than a Fully Successful performance rating at any time during the rating period”
- PDF page 8, grade 3: “On a case-by-case basis, employees who are formally notified during the performance year that their performance has improved to the Fully Successful level may request situational/ad-hoc telework”

**telework-21** · group `emergency-closure`  
Q: If my office closes for a snowstorm and I can't telework, what happens to my time?  
Expected: It depends on why. If the employee failed to prepare for reasonably anticipated conditions, they must use paid leave, paid time off or leave without pay. If emergency conditions (e.g., power loss, damage, evacuation) prevent safe telework, the supervisor may grant weather and safety leave.  
- PDF page 11, grade 3: “To the extent that an employee is unable to telework because they failed to make necessary preparations for reasonably anticipated conditions, the employee must use appropriate paid leave, paid time off, or leave”
- PDF page 11, grade 3: “the supervisor may, at their discretion, grant weather and safety leave consistent with Departmental policy.”

**telework-22** · group `position-suitability`  
Q: Can someone whose position is not normally suitable for telework ever telework?  
Expected: Yes, portions of the work may be teleworked on a situational basis if the supervisor deems it in the agency's best interest. The policy does not apply to employees whose duties require daily handling of secure materials or on-site activity every workday.  
- PDF page 7, grade 2: “This policy shall not apply to any employee whose official duties require on a”
- PDF page 7, grade 3: “there may be circumstances or portions of the employee's work”


### Held-out: ambiguous

**telework-23** · group `ineligibility-duration`  
Q: How long does the telework ineligibility last?  
Expected: Clarify which ineligibility: ordinary misconduct lasts up to two years; discipline for more than 5 days AWOL or prohibited computer use lasts until a non-permanent record is removed or is permanent for permanent records.  
- PDF page 7, grade 2: “maximum of two years from the effective date of the official disciplinary action”
- PDF page 7, grade 1: “absent without permission for more than 5 days”
- PDF page 8, grade 2: “For non-permanent records (e.g., reprimand), the prohibition from telework exists until the document is removed.”

**telework-24** · group `notice`  
Q: How much notice is required?  
Expected: Clarify which notice: on-site inspections need at least 24 hours; an employee ending an agreement gives proper written notice; management ending one strives to give as much advance notice as reasonably possible; for unscheduled telework the employee notifies the supervisor of the intent to telework.  
- PDF page 9, grade 2: “an employee may voluntarily terminate a telework agreement with proper notice to their supervisor”
- PDF page 10, grade 2: “give as much advance notice as reasonably possible”
- PDF page 10, grade 2: “Such inspections will be by appointment during the teleworker’s normal tour of duty and with advance notice of at least 24 hours.”
- PDF page 11, grade 2: “notify their supervisor of the intent to telework”

**telework-25** · group `training-role`  
Q: Which telework course do I need to take?  
Expected: Clarify the role: employees take “Telework Fundamentals – Employee Training” and supervisors take “Telework Fundamentals – Manager Training”.  
- PDF page 8, grade 2: “supervisors must complete the course titled, “Telework Fundamentals – Manager Training.””

**telework-26** · group `approval`  
Q: Who has to approve my telework?  
Expected: Clarify the arrangement: situational telework needs the supervisor's advance approval for each instance; telework as a reasonable accommodation requires approval by second-level management officials.  
- PDF page 5, grade 2: “Obtaining advance approval from their supervisor for each instance of situational/ad-hoc telework.”
- PDF page 12, grade 2: “reasonable accommodations that include telework arrangements will require approval by second-level management officials.”


### Held-out: no_answer

**telework-27** · group `international`  
Q: Can I telework from another country?  
Expected: The policy does not address teleworking from outside the United States.  
Evidence: none (the document should not answer this)

**telework-28** · group `mileage`  
Q: What mileage rate is reimbursed for driving to the office on a telework day?  
Expected: The policy does not specify any mileage reimbursement.  
Evidence: none (the document should not answer this)

**telework-29** · group `vpn`  
Q: Which VPN software must teleworkers install?  
Expected: The policy does not name any VPN software; it assigns IT guidance to the Office of the Chief Information Officer.  
Evidence: none (the document should not answer this)

**telework-30** · group `grievance-deadline`  
Q: What is the deadline for filing a grievance over a telework denial?  
Expected: The policy does not state a grievance deadline; it refers to the Administrative Grievance Procedures or negotiated grievance procedures.  
Evidence: none (the document should not answer this)

