from __future__ import annotations

import json
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from doc_grounded_rag.eval.dataset import (
    DatasetValidationError,
    EvaluationQuery,
    canonical_sha256,
    load_dataset,
    load_queries,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/evaluation/benefits_v1"


def _payloads() -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in (FIXTURE / "queries.jsonl").read_text(encoding="utf-8").splitlines()
    ]


def _write(path: Path, payloads: list[dict[str, Any]]) -> Path:
    path.write_text(
        "".join(json.dumps(payload) + "\n" for payload in payloads), encoding="utf-8"
    )
    return path


def test_development_only_review_manifest_requires_opt_in(tmp_path: Path) -> None:
    shutil.copy(FIXTURE / "chunks.jsonl", tmp_path)
    dev = [q for q in _payloads() if q["split"] == "dev"]
    _write(tmp_path / "queries.jsonl", dev)
    manifest = json.loads((FIXTURE / "manifest.json").read_text(encoding="utf-8"))
    queries = load_queries(
        tmp_path / "queries.jsonl", load_dataset(FIXTURE / "manifest.json").chunks
    )
    manifest["queries_sha256"] = canonical_sha256(
        [q.model_dump(mode="json") for q in queries]
    )
    manifest["split_counts"] = {"dev": len(dev), "test": 0}
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    assert load_dataset(path, allow_dev_only=True).queries == queries
    with pytest.raises(DatasetValidationError, match="test at least 1"):
        load_dataset(path)


def test_fixture_is_versioned_has_28_queries_and_all_required_categories() -> None:
    dataset = load_dataset(FIXTURE / "manifest.json")
    assert dataset.manifest.dataset_id == "fictional-benefits-queries.v1"
    assert len(dataset.queries) == 28
    assert len(dataset.chunks) == 14
    assert dataset.manifest.split_counts == {"dev": 16, "test": 12}
    assert {q.category for q in dataset.queries} == {
        "semantic",
        "exact_term",
        "acronym",
        "ambiguous",
        "no_answer",
    }
    assert sum(not q.answerable for q in dataset.queries) == 3
    for split in ("dev", "test"):
        assert any(q.split == split and not q.answerable for q in dataset.queries)
    for query in dataset.queries:
        assert query.answerable == bool(query.relevant_chunk_ids)
        assert set(query.evidence) == set(query.relevant_chunk_ids)
        assert query.expected_answer


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("relevant_chunk_ids", ["malformed"], "pattern"),
        ("query", "  ", "at least 1"),
        ("query_id", "", "at least 1"),
        ("answerable", False, "answerable"),
        ("answerable", "true", "boolean"),
        ("split", "train", "dev"),
        ("category", "no_answer", "no_answer"),
        ("schema_version", "evaluation_query.v0", "evaluation_query.v1"),
        ("unexpected", 1, "Extra inputs"),
    ],
)
def test_malformed_query_fields_are_rejected(
    tmp_path: Path, field: str, value: object, message: str
) -> None:
    payload = _payloads()[0]
    payload[field] = value
    corpus = load_dataset(FIXTURE / "manifest.json").chunks
    with pytest.raises(DatasetValidationError, match=message):
        load_queries(_write(tmp_path / "queries.jsonl", [payload]), corpus)


def test_well_formed_but_unknown_chunk_id_is_rejected(tmp_path: Path) -> None:
    payload = _payloads()[0]
    unknown = "unknown-p0-s0-e4-0123456789ab"
    payload.update(
        relevant_chunk_ids=[unknown],
        graded_relevance={unknown: 3},
        evidence={unknown: "text"},
    )
    corpus = load_dataset(FIXTURE / "manifest.json").chunks
    with pytest.raises(DatasetValidationError, match="unknown chunk ID"):
        load_queries(_write(tmp_path / "queries.jsonl", [payload]), corpus)


@pytest.mark.parametrize("grade", [0, 4, -1, 2.5, True, "3"])
def test_relevance_grades_are_strict_positive_integers(
    tmp_path: Path, grade: object
) -> None:
    payload = _payloads()[0]
    payload["graded_relevance"][payload["relevant_chunk_ids"][0]] = grade
    corpus = load_dataset(FIXTURE / "manifest.json").chunks
    with pytest.raises(DatasetValidationError):
        load_queries(_write(tmp_path / "queries.jsonl", [payload]), corpus)


@pytest.mark.parametrize(
    "problem",
    [
        "duplicate_label",
        "missing_grade",
        "extra_evidence",
        "wrong_evidence",
        "no_answer_label",
    ],
)
def test_label_inconsistencies_are_rejected(tmp_path: Path, problem: str) -> None:
    payload = _payloads()[0]
    if problem == "duplicate_label":
        payload["relevant_chunk_ids"] *= 2
    elif problem == "missing_grade":
        payload["graded_relevance"] = {}
    elif problem == "extra_evidence":
        payload["evidence"]["other-p0-s0-e4-0123456789ab"] = "text"
    elif problem == "wrong_evidence":
        payload["evidence"][payload["relevant_chunk_ids"][0]] = (
            "Unsupported evidence quote"
        )
    else:
        payload["category"], payload["answerable"] = "no_answer", False
    corpus = load_dataset(FIXTURE / "manifest.json").chunks
    with pytest.raises(DatasetValidationError):
        load_queries(_write(tmp_path / "queries.jsonl", [payload]), corpus)


def test_optional_grades_are_supported(tmp_path: Path) -> None:
    payload = _payloads()[0]
    del payload["graded_relevance"]
    corpus = load_dataset(FIXTURE / "manifest.json").chunks
    (query,) = load_queries(_write(tmp_path / "queries.jsonl", [payload]), corpus)
    assert query.graded_relevance is None


@pytest.mark.parametrize("problem", ["id", "text", "group"])
def test_duplicate_queries_and_cross_split_groups_are_rejected(
    tmp_path: Path, problem: str
) -> None:
    payloads = _payloads()[:2]
    if problem == "id":
        payloads[1]["query_id"] = payloads[0]["query_id"]
    elif problem == "text":
        payloads[1]["query"] = "  " + payloads[0]["query"].upper() + "  "
    else:
        payloads[1]["split"] = "test"
    corpus = load_dataset(FIXTURE / "manifest.json").chunks
    with pytest.raises(DatasetValidationError):
        load_queries(_write(tmp_path / "queries.jsonl", payloads), corpus)


@pytest.mark.parametrize(
    "raw", ["", "\n", "[]\n", '{"query_id":"a","query_id":"b"}\n', "broken\n"]
)
def test_jsonl_rejects_empty_malformed_and_duplicate_keys(
    tmp_path: Path, raw: str
) -> None:
    path = tmp_path / "queries.jsonl"
    path.write_text(raw, encoding="utf-8")
    with pytest.raises(DatasetValidationError):
        load_queries(path, ())


def test_changed_content_cannot_reuse_old_chunk_id(tmp_path: Path) -> None:
    chunks = load_dataset(FIXTURE / "manifest.json").chunks
    changed = replace(chunks[0], text=chunks[0].text.upper())
    with pytest.raises(DatasetValidationError, match="does not match content"):
        load_queries(FIXTURE / "queries.jsonl", (changed, *chunks[1:]))
    with pytest.raises(DatasetValidationError, match="duplicate chunk IDs"):
        load_queries(FIXTURE / "queries.jsonl", (*chunks, chunks[0]))


@pytest.mark.parametrize(
    "change", ["source_file", "query", "count", "chunking", "escape"]
)
def test_manifest_rejects_drift_and_invalid_metadata(
    tmp_path: Path, change: str
) -> None:
    target = tmp_path / "copied fixture"
    shutil.copytree(FIXTURE, target)
    if change == "source_file":
        records = [
            json.loads(line)
            for line in (target / "chunks.jsonl").read_text().splitlines()
        ]
        records[0]["source_file"] = "different.pdf"
        _write(target / "chunks.jsonl", records)
    elif change == "query":
        payloads = _payloads()
        payloads[0]["expected_answer"] = "Changed answer"
        _write(target / "queries.jsonl", payloads)
    else:
        manifest = json.loads((target / "manifest.json").read_text())
        if change == "count":
            manifest["split_counts"]["dev"] = 999
        elif change == "chunking":
            manifest["chunking"]["overlap"] = 999
        else:
            manifest["queries_file"] = "../elsewhere.jsonl"
        (target / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(DatasetValidationError):
        load_dataset(target / "manifest.json")


def test_fingerprints_survive_line_endings_and_json_whitespace(tmp_path: Path) -> None:
    target = tmp_path / "relocated fixture"
    shutil.copytree(FIXTURE, target)
    for name in ("queries.jsonl", "chunks.jsonl"):
        records = [
            json.loads(line) for line in (target / name).read_text().splitlines()
        ]
        (target / name).write_bytes(
            (
                "\r\n".join(json.dumps(r, separators=(",", ":")) for r in records)
                + "\r\n"
            ).encode()
        )
    assert (
        load_dataset(target / "manifest.json").manifest
        == load_dataset(FIXTURE / "manifest.json").manifest
    )


def test_builder_reproduces_fixture_from_other_working_directory(
    tmp_path: Path,
) -> None:
    target = tmp_path / "rebuilt fixture"
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/build_eval_fixture.py"),
            "--output-dir",
            str(target),
        ],
        cwd=tmp_path,
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    rebuilt = load_dataset(target / "manifest.json")
    original = load_dataset(FIXTURE / "manifest.json")
    assert rebuilt == original


def test_validation_cli_reports_success_and_failure(tmp_path: Path) -> None:
    args = [
        sys.executable,
        "-m",
        "doc_grounded_rag.eval.dataset",
        "--manifest",
        str(FIXTURE / "manifest.json"),
    ]
    result = subprocess.run(args, capture_output=True, text=True)
    assert result.returncode == 0
    assert json.loads(result.stdout)["queries"] == 28
    assert json.loads(result.stdout)["no_answer_queries"] == 3
    invalid = subprocess.run(
        [*args, "--chunks", str(tmp_path / "missing.jsonl")],
        capture_output=True,
        text=True,
    )
    assert invalid.returncode == 1
    assert json.loads(invalid.stdout)["succeeded"] is False


def test_schema_and_hash_are_deterministic() -> None:
    assert EvaluationQuery.model_json_schema()["additionalProperties"] is False
    assert canonical_sha256({"a": 1, "b": 2}) == canonical_sha256({"b": 2, "a": 1})


def test_exception_category_validates_as_answerable() -> None:
    payload = next(q for q in _payloads() if q["category"] == "semantic")
    query = EvaluationQuery.model_validate_json(
        json.dumps({**payload, "category": "exception"})
    )
    assert query.category == "exception" and query.answerable
