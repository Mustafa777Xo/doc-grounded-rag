# Engineering a local, cited policy answer

An employee asking when medical coverage starts needs the eligibility rule.
The enrollment deadline is also a genuine sentence in the policy, yet it
answers a different question. This distinction shaped how the project
retrieves passages, verifies claims and evaluates the final response.

**Retrieval.** Page and character coordinates travel from parsed PDF text
through SQLite and into citations. Dense and keyword retrieval share one
snapshot, and a cross-encoder scores the fused candidates. An early benefits
experiment reduced held-out MRR from 0.939 to 0.932. The team retained the
default and examined ranking changes. On a later agent-reviewed FMLA set,
hybrid MRR was 0.792 and reranked MRR was 0.875. Both achieved 1.000 recall
for the fused candidate pool; final top-five recall was 0.958 and 1.000,
respectively. Reranked p95 was 235.1 ms on its reference host.
[Sprint 3 evidence](benchmarks/s3-reference-host/agreement.md)

**Generation.** The local model receives a token-budgeted context. The
application maps cited IDs to the original spans and checks sentence support.
An unsupported claim produces an abstention; a failed tokenizer or model
produces a stage error. The lab lets a reviewer open the cited passage and
inspect either outcome. [Sprint 4 live assessment](sprints/SPRINT_4_EXECUTION_BOARD.md#sign-off-evidence)

**Evaluation changed the design.** On 16 fictional-benefits development
questions, retrieval placed labeled evidence first on every answerable case.
Published citation coverage and sentence support were both 1.000 even when
the system returned the wrong deadline. Seven ordinary questions were
withheld. A constrained quote attempt followed by a separate relevance check
recovered those seven and corrected the deadline. Reference token F1 rose
from 0.243 to 0.606. Both ambiguous questions requested clarification and the
two out-of-scope questions still abstained. Labels and model were fixed for
the comparison. [Per-question evidence](benchmarks/s5-quality-followups/README.md)

**Operating the result.** A missing index, unavailable model and unsupported
question need different responses. Component readiness, bounded retries,
run-linked stage events and a reproducible demo make those differences
observable. The release gate uses regression fixtures and a deterministic
evaluation; local model quality has its own pinned comparison.
[Runbook](operations-runbook.md)
