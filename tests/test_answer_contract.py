import json
from typing import Any

import pytest
from pydantic import ValidationError

from doc_grounded_rag.contracts import AnswerWithCitations, Citation, Claim


def grounded_payload() -> dict[str, Any]:
    first = Citation(
        citation_id="c1",
        doc_id="doc",
        chunk_id="chunk-a",
        source_file="policy.pdf",
        page=0,
        chunk_index=0,
        char_start=0,
        char_end=30,
    )
    second = Citation(
        citation_id="c2",
        doc_id="doc",
        chunk_id="chunk-b",
        source_file="policy.pdf",
        page=1,
        chunk_index=1,
    )
    answer = AnswerWithCitations(
        status="grounded_answer",
        answer_text="First claim. Second claim.",
        confidence=0.75,
        claims=(
            Claim(text="First claim.", citation_ids=("c1", "c2")),
            Claim(text="Second claim.", citation_ids=("c2",)),
        ),
        citations=(first, second),
    )
    return answer.model_dump(mode="json")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("claims", []),
        ("claims", [{"text": "First claim. Second claim."}]),
        ("claims", [{"text": "First claim. Second claim.", "citation_ids": []}]),
        (
            "claims",
            [{"text": "First claim. Second claim.", "citation_ids": ["missing"]}],
        ),
        (
            "claims",
            [
                {
                    "text": "First claim. Second claim.",
                    "citation_ids": ["c1", "c1", "c2"],
                }
            ],
        ),
        ("claims", [{"text": "First claim. Second claim.", "citation_ids": ["c1"]}]),
        ("answer_text", "First claim. Second claim. Extra uncited text."),
        ("confidence", 1.1),
        ("confidence", -0.1),
        ("confidence", True),
        ("status", "unknown"),
        ("grounded", False),
        ("schema_version", "v9000"),
    ],
)
def test_invalid_grounded_payload(field: str, value: object) -> None:
    payload = grounded_payload()
    payload[field] = value
    with pytest.raises(ValidationError):
        AnswerWithCitations.model_validate_json(json.dumps(payload))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("citation_id", "c2"),
        ("doc_id", " "),
        ("source_file", ""),
        ("page", -1),
        ("page", True),
        ("chunk_index", -1),
        ("char_end", None),
        ("char_start", None),
        ("char_end", 0),
        ("char_start", -1),
    ],
)
def test_invalid_citation_payload(field: str, value: object) -> None:
    payload = grounded_payload()
    payload["citations"][0][field] = value
    with pytest.raises(ValidationError):
        AnswerWithCitations.model_validate_json(json.dumps(payload))


def test_missing_citation_identity() -> None:
    payload = grounded_payload()
    del payload["citations"][0]["chunk_id"]
    with pytest.raises(ValidationError):
        AnswerWithCitations.model_validate_json(json.dumps(payload))


@pytest.mark.parametrize("status", ["insufficient_evidence", "generation_error"])
def test_non_answer_states(status: str) -> None:
    payload = dict(
        status=status, answer_text="No answer available.", claims=[], citations=[]
    )
    answer = AnswerWithCitations.model_validate_json(json.dumps(payload))
    assert answer.status == status and not answer.grounded
    for field in ("claims", "citations", "confidence"):
        with pytest.raises(ValidationError):
            AnswerWithCitations.model_validate_json(
                json.dumps({**payload, field: grounded_payload()[field]})
            )
