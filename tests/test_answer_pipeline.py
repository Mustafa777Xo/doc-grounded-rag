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
from doc_grounded_rag.contracts.generation import ModelReply
from doc_grounded_rag.eval.faithfulness_checks import check_claims
from doc_grounded_rag.generate import LocalChatProvider, ProviderError
from doc_grounded_rag.generate.quote_selection import (
    clarify_contrasting_rules,
    supporting_quotes,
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


def model_reply(
    fact: str, result: str = "answered", sentences: tuple[int, ...] = (), **extra: str
) -> str:
    return json.dumps(
        {
            "fact": fact,
            "result": result,
            "sentences": sentences,
            "clarify": "",
            **extra,
        }
    )


def subject_replies(covered: str) -> list[str]:
    return [
        json.dumps({"covers": "medical claims"}),
        json.dumps({"case": "claims", "covered": covered}),
    ]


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


def test_quotes_keep_their_own_sources() -> None:
    provider = Mock()
    provider.complete.side_effect = [
        model_reply(
            "Submit claims within 30 days. Contractors are not eligible.",
            sentences=(3, 1),
        ),
        *subject_replies("yes"),
    ]
    report = answer_retrieval(
        result(), Settings(docs_dir=Path(".")), provider=provider, offsets=offsets
    )
    assert report.answer.answer_text == (
        "Submit claims within 30 days. Contractors are not eligible."
    )
    assert [
        (c.citation_id, c.page, c.char_start, c.chunk_id)
        for c in report.answer.citations
    ] == [("c1", 0, 20, "ch0"), ("c2", 1, 20, "ch1")]
    assert report.to_dict()["citation_count"] == 2 and report.caution is None


@pytest.mark.parametrize(
    "raw,status,reason",
    [
        (
            model_reply("Not stated.", "missing", (1,)),
            "insufficient_evidence",
            "model_abstained",
        ),
        (
            model_reply("Claims are due in 90 days.", sentences=(1,)),
            "insufficient_evidence",
            "unsupported_claim",
        ),
        (
            model_reply("Claims are due.", sentences=(9,)),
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


def test_quote_about_another_subject_is_shown_with_a_caution() -> None:
    provider = Mock()
    provider.complete.side_effect = [
        model_reply("Submit claims within 30 days.", sentences=(1,)),
        *subject_replies("no"),
    ]
    report = answer_retrieval(
        result(), Settings(docs_dir=Path(".")), provider=provider, offsets=offsets
    )
    assert report.answer.answer_text == "Submit claims within 30 days."
    assert report.answer.grounded and report.reason is None
    assert report.to_dict()["caution"] == (
        "This may not answer your question. The quoted passage covers: medical claims."
    )
    # Neither call sees both the question and the passages.
    _, scope, case = (
        json.loads(call.args[0].user) for call in provider.complete.call_args_list
    )
    assert scope == {
        "passages": ["Submit claims within 30 days. Attach an itemized receipt."],
        "quotes": ["Submit claims within 30 days."],
    }
    assert case == {
        "covers": "medical claims",
        "quotes": ["Submit claims within 30 days."],
        "question": "When are claims due?",
    }


def test_malformed_subject_reply_is_an_error_and_publishes_nothing() -> None:
    provider = Mock()
    provider.complete.side_effect = [
        model_reply("Submit claims within 30 days.", sentences=(1,)),
        "{}",
    ]
    report = answer_retrieval(
        result(), Settings(docs_dir=Path(".")), provider=provider, offsets=offsets
    )
    assert report.failed and report.reason == "InvalidModelReply"
    assert report.error_stage == "reply_validation" and not report.answer.claims


@pytest.mark.parametrize(
    "clarify,shown",
    [
        ("Which deadline do you mean?", "Which deadline do you mean?"),
        ("Do you mean the deadline for", "Which case do you mean?"),
    ],
)
def test_ambiguous_question_is_asked_back(clarify: str, shown: str) -> None:
    provider = Mock()
    provider.complete.return_value = model_reply("", "ambiguous", clarify=clarify)
    report = answer_retrieval(
        result(), Settings(docs_dir=Path(".")), provider=provider, offsets=offsets
    )
    assert report.reason == "clarification_needed"
    assert report.answer.answer_text == shown and not report.answer.claims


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


QUOTES = tuple(
    Claim(text=text, citation_ids=(f"c{i}",))
    for i, text in enumerate(
        (
            "The penalty is 20% if the value is overstated.",
            "The penalty is 40% if the value is grossly over- stated.",
            "The fee is $10,000.",
        ),
        1,
    )
)


@pytest.mark.parametrize(
    "fact,sentences,expected",
    [
        ("The penalty is 40% for a grossly overstated value.", (2,), (2,)),
        # The right fact, pointed at the neighboring sentence or at none.
        ("The penalty is 40% for a grossly overstated value.", (1,), (2,)),
        ("The penalty is 20% of the value.", (), (1,)),
        ("$10,000", (3,), (3,)),
        # No quote carries the number or the wording.
        ("The penalty is 60% of the value.", (1, 2), ()),
        ("Volunteers may deduct mileage.", (1,), ()),
        ("", (1,), ()),
    ],
)
def test_quotes_must_carry_the_stated_fact(
    fact: str, sentences: tuple[int, ...], expected: tuple[int, ...]
) -> None:
    reply = ModelReply(fact=fact, result="answered", sentences=sentences, clarify="")
    assert supporting_quotes(reply, "How much is the penalty?", QUOTES) == tuple(
        QUOTES[n - 1] for n in expected
    )


def test_passages_without_a_quotable_sentence_skip_the_model() -> None:
    source = result()
    heading = replace(source.candidates[0].chunk, text="LEAVE POLICY", char_end=32)
    provider = Mock()
    report = answer_retrieval(
        replace(source, candidates=(replace(source.candidates[0], chunk=heading),)),
        Settings(docs_dir=Path(".")),
        provider=provider,
        offsets=offsets,
    )
    assert report.reason == "no_quotable_sentence" and not report.failed
    provider.complete.assert_not_called()


def test_quote_with_a_conflicting_passage_is_withheld() -> None:
    source = result()
    conflict = source.candidates[1]
    other = "Submit claims within 90 days."
    conflict = replace(
        conflict, chunk=replace(conflict.chunk, text=other, char_end=20 + len(other))
    )
    provider = Mock()
    provider.complete.return_value = model_reply(
        "Submit claims within 30 days.", sentences=(1,)
    )
    report = answer_retrieval(
        replace(source, candidates=(source.candidates[0], conflict)),
        Settings(docs_dir=Path(".")),
        provider=provider,
        offsets=offsets,
    )
    assert report.reason == "unsupported_claim" and not report.answer.claims


def test_contrasting_rules_are_asked_back_by_the_local_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = result()
    texts = (
        "Unused summer passes can carry into the next year.",
        "Unused winter passes do not carry into the next year.",
    )
    candidates = tuple(
        replace(c, chunk=replace(c.chunk, text=text, char_end=20 + len(text)))
        for c, text in zip(source.candidates, texts)
    )
    complete = Mock(
        side_effect=[
            model_reply("Unused summer passes can carry over.", sentences=(1,)),
            json.dumps({"subjects": ["summer passes", "winter passes"]}),
        ]
    )
    monkeypatch.setattr(LocalChatProvider, "complete", complete)
    query = RetrievalQuery("q1", "Can unused passes carry into next year?", "passes")
    report = answer_retrieval(
        replace(source, query=query, candidates=candidates),
        Settings(docs_dir=Path(".")),
        offsets=offsets,
    )
    assert report.reason == "clarification_needed"
    assert report.answer.answer_text == "Do you mean summer passes or winter passes?"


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
