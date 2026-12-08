import io
import json
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock

import pytest

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts import (
    Chunk,
    PackedContext,
    PackedSegment,
    RetrievalCandidate,
    RetrievalQuery,
    RetrievalResult,
    RetrieverSource,
    ScoreProvenance,
)
from doc_grounded_rag.contracts.answer import AnswerWithCitations, Citation, Claim
from doc_grounded_rag.eval.faithfulness_checks import check_claims
from doc_grounded_rag.generate import (
    InvalidModelReply,
    LocalChatProvider,
    ProviderError,
)
from doc_grounded_rag.generate.quote_selection import (
    clarify_contrasting_rules,
    select_responsive_quote,
)
from doc_grounded_rag.pipeline.answer_pipeline import main
from doc_grounded_rag.pipeline.answer_service import answer_retrieval


def result() -> RetrievalResult:
    evidence = (
        "Submit claims within 30 days. Attach an itemized receipt.",
        "Contractors are not eligible.",
        "Submit claims within 30 days.",
    )
    candidates = tuple(
        RetrievalCandidate(
            chunk=Chunk(
                doc_id="policy",
                chunk_id=f"ch{i}",
                source_file="policy.pdf",
                page=i,
                chunk_index=i,
                char_start=20,
                char_end=20 + len(text),
                text=text,
            ),
            rank=i + 1,
            scores=ScoreProvenance(dense_score=1.0),
            sources=frozenset({RetrieverSource.DENSE}),
        )
        for i, text in enumerate(evidence)
    )
    return RetrievalResult(
        RetrievalQuery("q1", "When are claims due?", "when are claims due"),
        candidates,
        "db",
        "collection",
        "model",
        "rev",
        8,
    )


def offsets(text: str) -> list[tuple[int, int]]:
    return [(i, i + 1) for i in range(len(text))]


def test_checks_and_mapping_on_reviewable_fixtures() -> None:
    evidence = {f"c{i}": c.chunk.text for i, c in enumerate(result().candidates, 1)}
    cases = [
        json.loads(line)
        for line in (Path(__file__).parent / "fixtures/generation/claims.jsonl")
        .read_text()
        .splitlines()
    ]
    for case in cases:
        report = check_claims([(case["text"], case["refs"])], evidence)
        assert report.citation_coverage == float(case["covered"])
        assert report.supported_fraction == float(case["supported"])
    assert check_claims([], evidence).citation_coverage is None
    mixed = check_claims([(case["text"], case["refs"]) for case in cases], evidence)
    assert mixed.citation_coverage == 5 / 7 and mixed.supported_fraction == 2 / 7
    provider = Mock()
    provider.complete.return_value = json.dumps(
        {
            "status": "grounded_answer",
            "claims": [
                {"text": c["text"], "citation_ids": c["refs"]} for c in cases[:2]
            ],
        }
    )
    report2 = answer_retrieval(
        result(), Settings(docs_dir=Path(".")), provider=provider, offsets=offsets
    )
    assert report2.answer.status == "grounded_answer"
    assert [
        (c.citation_id, c.page, c.char_start, c.chunk_id)
        for c in report2.answer.citations
    ] == [("c1", 0, 20, "ch0"), ("c3", 2, 20, "ch2")]
    assert report2.to_dict()["citation_count"] == 2


@pytest.mark.parametrize(
    "raw,status,reason",
    [
        (
            '{"status":"insufficient_evidence","claims":[]}',
            "insufficient_evidence",
            "model_abstained",
        ),
        (
            '{"status":"grounded_answer","claims":[{"text":"Due in 90 days.",'
            '"citation_ids":["c1"]}]}',
            "insufficient_evidence",
            "unsupported_claim",
        ),
        (
            '{"status":"grounded_answer","claims":[{"text":"Due.","citation_ids":[]}]}',
            "generation_error",
            "InvalidModelReply",
        ),
        ("bad", "generation_error", "InvalidModelReply"),
    ],
)
def test_strict_failures_never_emit_claims(raw: str, status: str, reason: str) -> None:
    provider = Mock()
    provider.complete.return_value = raw
    report = answer_retrieval(
        result(), Settings(docs_dir=Path(".")), provider=provider, offsets=offsets
    )
    assert (report.answer.status, report.reason) == (status, reason)
    assert not report.answer.claims and not report.answer.citations


def test_empty_context_and_provider_failure_are_distinct() -> None:
    provider = Mock()
    settings = Settings(docs_dir=Path("."), generation_evidence_tokens=0)
    report = answer_retrieval(result(), settings, provider=provider, offsets=offsets)
    assert report.reason == "empty_context"
    provider.complete.assert_not_called()
    provider.complete.side_effect = ProviderError("server failed")
    settings.generation_evidence_tokens = 1000
    error = answer_retrieval(result(), settings, provider=provider, offsets=offsets)
    assert error.failed and error.error_stage == "generation"


@pytest.mark.parametrize(
    "first,second",
    [
        ("Contractors are eligible.", "Contractors are not eligible."),
        ("Submit within 30 days.", "Submit within 90 days."),
    ],
)
def test_exact_quote_with_a_conflicting_packed_sentence_is_flagged(
    first: str, second: str
) -> None:
    checks = check_claims([(first, ["c1"])], {"c1": first, "c2": second})
    assert checks.citation_coverage == 1 and checks.flagged_claims == (1,)


def test_batch_continues_after_failures(tmp_path: Path) -> None:
    batch = tmp_path / "questions.txt"
    batch.write_text("One?\n\nTwo?\n", encoding="utf-8")
    output = io.StringIO()
    assert (
        main(
            ["--batch", str(batch), "--index", str(tmp_path / "missing.sqlite")],
            stdout=output,
        )
        == 1
    )
    rows = [json.loads(line) for line in output.getvalue().splitlines()]
    assert [r["question"] for r in rows] == ["One?", "Two?"]
    assert all(
        r["error_stage"] == "index" and r["answer"]["status"] == "generation_error"
        for r in rows
    )


def test_malformed_retrieval_with_conflicting_chunk_is_a_packing_error() -> None:
    retrieved = result()
    original = retrieved.candidates[0]
    conflicting = replace(original, chunk=replace(original.chunk, page=9))
    bad = replace(retrieved, candidates=(original, conflicting))
    provider = Mock()
    report = answer_retrieval(
        bad, Settings(docs_dir=Path(".")), provider=provider, offsets=offsets
    )
    assert report.failed and report.error_stage == "context_packing"
    assert "conflicting source" in report.answer.answer_text
    provider.complete.assert_not_called()


def test_native_recovery_preserves_provenance_and_rechecks_other_passages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = result()
    quote = "Submit claims within 30 days."
    replies = [
        json.dumps(
            {
                "status": "grounded_answer",
                "claims": [{"text": "Due in 30 days.", "citation_ids": ["c1"]}],
            }
        ),
        json.dumps({"quote": quote}),
        '{"verdict":"answered"}',
    ]
    complete = Mock(side_effect=replies)
    monkeypatch.setattr(LocalChatProvider, "complete", complete)
    report = answer_retrieval(source, Settings(docs_dir=Path(".")), offsets=offsets)
    assert report.focused_quote_used and report.answer.answer_text == quote
    assert [c.chunk_id for c in report.answer.citations] == ["ch0"]
    assert (
        quote
        in complete.call_args_list[1]
        .args[0]
        .response_schema["properties"]["quote"]["enum"]
    )
    conflict = source.candidates[1]
    other = "Submit claims within 90 days."
    conflict = replace(
        conflict, chunk=replace(conflict.chunk, text=other, char_end=20 + len(other))
    )
    monkeypatch.setattr(LocalChatProvider, "complete", Mock(side_effect=replies))
    report = answer_retrieval(
        replace(source, candidates=(source.candidates[0], conflict)),
        Settings(docs_dir=Path(".")),
        offsets=offsets,
    )
    assert not report.focused_quote_used
    assert report.reason == "unsupported_claim" and not report.answer.claims


def test_recovery_rejects_missing_or_fabricated_evidence() -> None:
    chunk = result().candidates[0].chunk
    lead = PackedSegment(Citation.from_chunk("c1", chunk), chunk.text)
    provider = Mock()
    provider.complete.side_effect = [
        '{"quote":"Attach an itemized receipt."}',
        '{"verdict":"missing"}',
    ]
    assert select_responsive_quote(provider, "Which bicycle is covered?", lead) is None
    provider.complete.side_effect = ['{"quote":"Never submit receipts."}']
    with pytest.raises(InvalidModelReply):
        select_responsive_quote(provider, "What do I need?", lead)


@pytest.mark.parametrize(
    "subjects,clarification",
    [
        (
            ["summer passes", "winter passes"],
            "Do you mean summer passes or winter passes?",
        ),
        (["free rides", "winter passes"], None),
        (["passes", "winter passes"], None),
        ([], None),
    ],
)
def test_clarification_requires_distinct_source_phrases(
    subjects: list[str], clarification: str | None
) -> None:
    first = "Unused summer passes can carry into the next year."
    second = "Unused winter passes do not carry into the next year."
    citation = Citation.from_chunk("c1", result().candidates[0].chunk)
    other = Citation.from_chunk("c2", result().candidates[1].chunk)
    answer = AnswerWithCitations(
        status="grounded_answer",
        answer_text=first,
        claims=(Claim(text=first, citation_ids=("c1",)),),
        citations=(citation,),
    )
    context = PackedContext(
        (PackedSegment(citation, first), PackedSegment(other, second)), 24, 32, False
    )
    provider = Mock()
    provider.complete.return_value = json.dumps({"subjects": subjects})
    assert (
        clarify_contrasting_rules(
            provider, "Can unused passes carry into next year?", answer, context
        )
        == clarification
    )
    assert (
        clarify_contrasting_rules(
            provider, "Can unused summer passes carry into next year?", answer, context
        )
        is None
    )
