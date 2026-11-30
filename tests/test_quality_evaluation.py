from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from rag.config import Settings
from rag.contracts import (
    AnswerWithCitations,
    PackedContext,
    PackedSegment,
    RetrievalResult,
)
from rag.contracts.answer import Citation, Claim
from rag.contracts.retrieval import RetrievalMode
from rag.embed import HashEmbeddingProvider
from rag.eval.answer_metrics import reference_f1, rejected_claim_counts, score_answer
from rag.eval.dataset import DatasetPin, DatasetValidationError, load_dataset
from rag.eval.quality_report import Baseline, QualityReport, compare, diagnose
from rag.generate import GroundedPrompt
from rag.pipeline.answer_service import AnswerReport, answer_retrieval
from rag.pipeline.embed_index_pipeline import build_embed_index_pipeline
from rag.pipeline.evaluation_pipeline import evaluate, main

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/evaluation/benefits_v1"
PIN = ROOT / "configs/evaluation/benefits-v1.pin.json"
CI_BASELINE = ROOT / "configs/evaluation/benefits-ci.baseline.json"


class FirstSentence:
    def complete(self, prompt: GroundedPrompt, *, timeout_seconds: float) -> str:
        first = json.loads(prompt.user)["evidence"][0]
        text = first["text"].split(". ", 1)[0].rstrip(".") + "."
        return json.dumps(
            {
                "status": "grounded_answer",
                "claims": [{"text": text, "citation_ids": [first["citation_id"]]}],
            }
        )


def run_fixture(directory: Path) -> Path:
    dataset = load_dataset(FIXTURE / "manifest.json")
    settings = Settings(
        docs_dir=directory,
        vector_index_path=directory / "fixture.sqlite",
        vector_collection_name="ci",
        generation_model="deterministic-first-sentence",
        generation_evidence_tokens=1024,
        final_result_count=5,
    )
    build_embed_index_pipeline(
        index_path=settings.vector_index_path,
        collection_name="ci",
        provider=HashEmbeddingProvider(),
        logger=logging.Logger("ci"),
    ).run(FIXTURE / "chunks.jsonl")

    def generate(result: RetrievalResult, settings: Settings) -> AnswerReport:
        return answer_retrieval(
            result,
            settings,
            provider=FirstSentence(),
            offsets=lambda text: [(i, i + 1) for i in range(len(text))],
        )

    return evaluate(
        dataset,
        DatasetPin.model_validate_json(PIN.read_bytes()),
        settings,
        split="dev",
        mode=RetrievalMode.KEYWORD,
        k=5,
        runs=directory / "runs",
        modes=[RetrievalMode.KEYWORD],
        generate=generate,
        model_identity={"fixture": "first-sentence.v1"},
    )


def test_ci_pipeline_matches_pinned_floor(tmp_path: Path) -> None:
    directory = run_fixture(tmp_path)
    report = QualityReport.model_validate_json((directory / "report.json").read_bytes())
    assert len(report.cases) == 16
    assert len(json.loads((directory / "answers.json").read_bytes())) == 16
    assert "Priority investigations" in (directory / "report.md").read_text(
        encoding="utf-8"
    )
    assert (
        main(
            [
                "compare",
                "--baseline",
                str(CI_BASELINE),
                "--candidate",
                str(directory / "baseline.json"),
            ]
        )
        == 0
    )
    baseline = Baseline.model_validate_json(CI_BASELINE.read_bytes())
    degraded = report.baseline.model_copy(deep=True)
    degraded.metrics["citation_coverage"] = 0
    assert compare(baseline, degraded)[0].startswith("citation_coverage")
    file = tmp_path / "degraded.json"
    file.write_text(degraded.model_dump_json())
    assert (
        main(["compare", "--baseline", str(CI_BASELINE), "--candidate", str(file)]) == 1
    )
    with pytest.raises(ValueError, match="split differs"):
        compare(baseline, degraded.model_copy(update={"split": "test"}))


def test_hand_calculated_reference_scores() -> None:
    assert rejected_claim_counts('{"claims":[{"text":"Invented."}]}', {}) == (1, 1, 1)
    assert rejected_claim_counts("invalid", {}) == (0, 0, 0)
    assert reference_f1("30 days", "30 DAYS.") == 1
    assert reference_f1("30 days", "days") == pytest.approx(2 / 3)
    assert reference_f1("30 days", "six weeks") == 0
    assert reference_f1("30 days", "30 days days") == pytest.approx(4 / 5)


def test_source_integrity_and_outcomes() -> None:
    dataset = load_dataset(FIXTURE / "manifest.json")
    q = dataset.queries[0]
    chunks = {c.chunk_id: c for c in dataset.chunks}
    src = chunks[q.relevant_chunk_ids[0]]
    citation = Citation.from_chunk("c1", src)
    context = PackedContext((PackedSegment(citation, src.text),), 25, 100, False)
    text = src.text.split(". ")[0] + "."
    claim = Claim(text=text, citation_ids=("c1",))
    answer = AnswerWithCitations(
        status="grounded_answer",
        answer_text=text,
        claims=(claim,),
        citations=(citation,),
    )
    good = score_answer(q, answer, context, chunks)
    assert (
        good.evidence_completeness == 1
        and good.unsupported_claims == good.uncited_claims == 0
    )
    wrong = answer.model_copy(
        update={"citations": (citation.model_copy(update={"page": 9}),)}
    )
    scores = score_answer(q, wrong, context, chunks)
    assert (
        scores.evidence_completeness == 0
        and scores.unsupported_claims == scores.uncited_claims == 1
    )
    # Valid source ID, invented quantity.
    invented = claim.model_copy(
        update={"text": "Regular employees qualify after 99 days."}
    )
    bad = answer.model_copy(
        update={"claims": (invented,), "answer_text": invented.text}
    )
    scores = score_answer(q, bad, context, chunks)
    assert scores.unsupported_claims == 1 and scores.uncited_claims == 0
    no_answer = next(q for q in dataset.queries if not q.answerable)
    abstain = AnswerWithCitations(
        status="insufficient_evidence",
        answer_text="Insufficient",
        claims=(),
        citations=(),
    )
    assert score_answer(q, abstain, context, chunks).outcome == "false_abstention"
    assert (
        score_answer(no_answer, abstain, context, chunks).outcome
        == "correct_abstention"
    )
    assert score_answer(no_answer, answer, context, chunks).outcome == "false_answer"
    assert (
        score_answer(
            no_answer,
            abstain.model_copy(update={"status": "generation_error"}),
            None,
            chunks,
        ).outcome
        == "pipeline_error"
    )


@pytest.mark.parametrize(
    "label,hybrid,retrieved,packed",
    [
        ("retrieval_miss", False, False, False),
        ("rerank_miss", True, False, False),
        ("chunking_miss", True, True, False),
        ("insufficient_evidence_false_negative", True, True, True),
    ],
)
def test_diagnoses_retention_failures(
    label: str, hybrid: bool, retrieved: bool, packed: bool
) -> None:
    q = load_dataset(FIXTURE / "manifest.json").queries[0]
    ids = set(q.relevant_chunk_ids)
    abstain = AnswerWithCitations(
        status="insufficient_evidence", answer_text="", claims=(), citations=()
    )
    finding = diagnose(
        q,
        score_answer(q, abstain, None, {}),
        error=None,
        stage=None,
        reason="model_abstained",
        retrieved=ids if retrieved else set(),
        hybrid=ids if hybrid else None,
        packed_text=q.evidence if packed else {},
    )
    assert finding and finding.category == label


def test_invalid_chunk_diagnostic_includes_jsonl_row(tmp_path: Path) -> None:
    rows = (FIXTURE / "chunks.jsonl").read_text().splitlines()
    rows[1] = "{}"
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text("\n".join(rows), encoding="utf-8")
    with pytest.raises(DatasetValidationError, match=r"chunks.jsonl:2:"):
        load_dataset(FIXTURE / "manifest.json", chunks_path=chunks)
