"""Auditable per-question diagnoses and portable regression baselines."""

from __future__ import annotations

from collections import Counter
from statistics import mean, pstdev
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from doc_grounded_rag.eval.answer_metrics import AnswerScores
from doc_grounded_rag.eval.dataset import DatasetPin, EvaluationQuery


class Finding(BaseModel):
    category: str
    rationale: str


def diagnose(
    query: EvaluationQuery,
    scores: AnswerScores,
    *,
    error: str | None,
    stage: str | None,
    reason: str | None,
    retrieved: set[str],
    hybrid: set[str] | None,
    packed_text: dict[str, str],
) -> Finding | None:
    if error:
        if stage in ("citation_mapping", "reply_validation"):
            category = (
                "citation_miss" if "citation" in error.lower() else "generation_miss"
            )
        elif stage in ("index", "dense", "keyword", "fusion", "reranking"):
            category = "retrieval_error"
        else:
            category = "pipeline_error"
        return Finding(category=category, rationale=f"{stage}: {error}")
    if scores.outcome == "correct_abstention":
        return None
    if scores.outcome in ("false_answer", "cautioned_false_answer"):
        return Finding(
            category="generation_miss", rationale="The reference requires abstention."
        )
    relevant = set(query.relevant_chunk_ids)
    if not relevant & retrieved:
        if hybrid is not None and relevant & hybrid:
            return Finding(
                category="rerank_miss",
                rationale="A labeled hit in hybrid top-k disappeared after reranking.",
            )
        return Finding(
            category="retrieval_miss",
            rationale="No labeled chunk reached the final retrieval result.",
        )
    if not any(
        quote in packed_text.get(key, "") for key, quote in query.evidence.items()
    ):
        return Finding(
            category="chunking_miss",
            rationale="Labeled evidence was shortened or omitted during packing.",
        )
    if scores.uncited_claims or scores.off_label_claims:
        return Finding(
            category="citation_miss",
            rationale="A published claim lacks a valid, labeled source.",
        )
    if scores.unsupported_claims or reason == "unsupported_claim":
        return Finding(
            category="generation_miss",
            rationale="The sentence-support check flagged a claim.",
        )
    if query.category == "ambiguous":
        if scores.ambiguity_outcome == "supported_alternatives":
            return None
        if scores.ambiguity_outcome == "clarification_requested":
            return Finding(
                category="ambiguous",
                rationale="Review the clarification against the reference.",
            )
        return Finding(
            category="ambiguous",
            rationale="The reference expects clarification. Review interpretations.",
        )
    if scores.outcome == "false_abstention":
        return Finding(
            category="insufficient_evidence_false_negative",
            rationale="The model abstained with labeled evidence in context.",
        )
    if scores.evidence_completeness != 1:
        return Finding(
            category="generation_miss",
            rationale="A labeled excerpt is missing. Review possible paraphrases.",
        )
    return None


class Case(BaseModel):
    query_id: str
    # None in reports written before per-category reporting.
    category: str | None = None
    question: str
    expected: str
    observed: str
    scores: AnswerScores
    retrieval: dict[str, float] | None
    missed_chunks: list[str]
    finding: Finding | None
    proposed_claims: int
    proposed_unsupported: int


class Baseline(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    schema_version: Literal["quality_baseline.v1"]
    run_id: str = Field(min_length=1)
    dataset_pin: DatasetPin
    selected_queries_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    split: Literal["dev", "test"]
    mode: str
    k: int = Field(gt=0)
    metrics: dict[str, float | None]
    injected: bool


def summarize(cases: list[Case]) -> dict[str, float | None]:
    answerable = [c for c in cases if c.scores.reference_f1 is not None]
    claims = sum(c.scores.claims for c in cases)
    proposals = sum(c.proposed_claims for c in cases)
    counts = Counter(c.scores.outcome for c in cases)
    ambiguous = Counter(
        c.scores.ambiguity_outcome for c in cases if c.scores.ambiguity_outcome
    )
    ordinary = [c for c in answerable if c.scores.ambiguity_outcome is None]
    scores: dict[str, float | None] = dict(
        off_label_claims=sum(c.scores.off_label_claims for c in cases),
        ordinary_answerable_questions=len(ordinary),
        ordinary_false_abstentions=sum(
            c.scores.outcome == "false_abstention" for c in ordinary
        ),
        ambiguous_questions=ambiguous.total(),
        ambiguous_supported_alternatives=ambiguous["supported_alternatives"],
        ambiguous_partial_alternatives=ambiguous["partial_alternatives"],
        ambiguous_no_supported_alternative=ambiguous["no_supported_alternative"],
        ambiguous_abstentions_for_review=ambiguous["abstained_for_review"],
        ambiguous_clarifications_requested=ambiguous["clarification_requested"],
        ambiguous_pipeline_errors=ambiguous["pipeline_error"],
        citation_coverage=1 - sum(c.scores.uncited_claims for c in cases) / claims
        if claims
        else None,
        faithfulness=1 - sum(c.scores.unsupported_claims for c in cases) / claims
        if claims
        else None,
        unsupported_claim_rate=sum(c.scores.unsupported_claims for c in cases) / claims
        if claims
        else None,
        proposed_unsupported_rate=sum(c.proposed_unsupported for c in cases) / proposals
        if proposals
        else None,
        abstention_rate=(counts["false_abstention"] + counts["correct_abstention"])
        / len(cases),
        false_abstentions=counts["false_abstention"],
        correct_abstentions=counts["correct_abstention"],
        false_answers=counts["false_answer"],
        cautioned_false_answers=counts["cautioned_false_answer"],
        cautioned_answerable=sum(c.scores.cautioned for c in answerable),
        pipeline_errors=counts["pipeline_error"],
        reference_f1=mean(c.scores.reference_f1 or 0 for c in answerable)
        if answerable
        else None,
        evidence_completeness=mean(
            c.scores.evidence_completeness or 0 for c in answerable
        )
        if answerable
        else None,
    )
    for metric in ("precision_at_k", "recall_at_k", "reciprocal_rank", "ndcg_at_k"):
        values = [c.retrieval[metric] if c.retrieval else 0 for c in answerable]
        name = "mrr" if metric == "reciprocal_rank" else metric
        scores[name] = mean(values) if values else None
        scores[name + "_sd"] = pstdev(values) if values else None
    return scores


def by_category(cases: list[Case]) -> dict[str, dict[str, float | None]]:
    """Summaries per question category, so aggregates never hide a category."""
    groups: dict[str, list[Case]] = {}
    for case in cases:
        groups.setdefault(case.category or "uncategorized", []).append(case)
    return {
        name: {"questions": len(group), **summarize(group)}
        for name, group in sorted(groups.items())
    }


CATEGORY_COLUMNS = (
    ("Questions", "questions"),
    ("Recall@k", "recall_at_k"),
    ("MRR", "mrr"),
    ("Reference F1", "reference_f1"),
    ("False abstentions", "false_abstentions"),
    ("Correct abstentions", "correct_abstentions"),
    ("False answers", "false_answers"),
    ("False answers with a warning", "cautioned_false_answers"),
    ("Clarifications", "ambiguous_clarifications_requested"),
    ("Pipeline errors", "pipeline_errors"),
)


def compare(baseline: Baseline, candidate: Baseline) -> list[str]:
    fields = (
        "dataset_pin",
        "selected_queries_sha256",
        "split",
        "mode",
        "k",
        "injected",
    )
    for field in fields:
        if getattr(baseline, field) != getattr(candidate, field):
            raise ValueError(f"Incomparable baseline: {field} differs")
    regressions = []
    higher = (
        "recall_at_k",
        "mrr",
        "ndcg_at_k",
        "citation_coverage",
        "faithfulness",
        "evidence_completeness",
    )
    lower = ["pipeline_errors", "false_answers", "false_abstentions"]
    lower.extend(
        name
        for name in (
            "off_label_claims",
            "ordinary_false_abstentions",
            "cautioned_false_answers",
        )
        if name in baseline.metrics
    )
    for name in (*higher, *lower):
        if name not in baseline.metrics or name not in candidate.metrics:
            raise ValueError(f"Missing gate metric {name}")
        before, after = baseline.metrics[name], candidate.metrics[name]
        if before is None:
            continue
        if after is None or (
            after < before - 1e-9 if name in higher else after > before + 1e-9
        ):
            regressions.append(f"{name}: {before:.6g} -> {after}")
    return regressions


class QualityReport(BaseModel):
    schema_version: Literal["quality_report.v1"] = "quality_report.v1"
    baseline: Baseline
    created_at: str
    cases: list[Case]

    def markdown(self) -> str:
        def cell(text: str) -> str:
            return " ".join(text.split()).replace("|", r"\|").replace("<", "&lt;")

        lines = [
            "# Evaluation " + self.baseline.run_id,
            "",
            f"{self.baseline.dataset_pin.dataset_id} · {self.baseline.split} "
            f"· {self.baseline.mode}",
            "",
            "## Metrics",
            "",
            "| Metric | Value |",
            "| --- | ---: |",
        ]
        for metric, value in self.baseline.metrics.items():
            lines.append(
                f"| {metric} | {value:.4f} |"
                if value is not None
                else f"| {metric} | N/A |"
            )
        lines.extend(
            [
                "",
                "## By category",
                "",
                "| Category | " + " | ".join(n for n, _ in CATEGORY_COLUMNS) + " |",
                "| --- |" + " ---: |" * len(CATEGORY_COLUMNS),
            ]
        )
        for name, metrics in by_category(self.cases).items():
            values = [
                "N/A" if metrics[key] is None else f"{metrics[key]:.4g}"
                for _, key in CATEGORY_COLUMNS
            ]
            lines.append(f"| {name} | " + " | ".join(values) + " |")
        lines.extend(["", "## Priority investigations", ""])
        counts = Counter(c.finding.category for c in self.cases if c.finding)
        actions = {
            "chunking_miss": "Inspect source spans and the evidence token budget",
            "retrieval_miss": "Review the missed chunk IDs in all four methods",
            "rerank_miss": "Compare hybrid ranks before and after reranking",
            "generation_miss": "Compare the raw model claim with the labeled excerpt",
            "citation_miss": "Trace the selected citation to the labeled source",
            "insufficient_evidence_false_negative": "Review abstentions with evidence",
            "ambiguous": "Source-review which interpretations need clarification",
        }
        for category, count in counts.most_common(3):
            ids = ", ".join(
                c.query_id
                for c in self.cases
                if c.finding and c.finding.category == category
            )
            action = actions.get(category, "Inspect the recorded stage error")
            lines.append(f"- {action}. {category} ({count}) · {ids}")
        if not counts:
            lines.append("No cases flagged.")
        lines.extend(
            [
                "",
                "## Questions",
                "",
                "| Question | Expected | Observed | Finding |",
                "| --- | --- | --- | --- |",
            ]
        )
        for c in self.cases:
            finding = (
                f"{c.finding.category}: {c.finding.rationale}"
                if c.finding
                else "Passed proxy checks"
            )
            if c.scores.ambiguity_outcome:
                finding += f" ({c.scores.ambiguity_outcome})"
            if c.scores.cautioned:
                finding += " (shown with a warning)"
            lines.append(
                "| "
                + " | ".join(
                    map(
                        cell,
                        [
                            f"{c.query_id} · {c.question}",
                            c.expected,
                            c.observed,
                            finding,
                        ],
                    )
                )
                + " |"
            )
        return "\n".join(lines) + "\n"
