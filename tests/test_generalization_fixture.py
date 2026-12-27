from __future__ import annotations

import json
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from doc_grounded_rag.chunking import ChunkingPolicy
from doc_grounded_rag.eval.dataset import DatasetPin, load_dataset, read_json
from doc_grounded_rag.eval.fixture import label_queries, write_dataset

ROOT = Path(__file__).resolve().parents[1]
BENEFITS = ROOT / "tests/fixtures/evaluation/benefits_v1"
TELEWORK = ROOT / "tests/fixtures/evaluation/doi_telework_v1"
BUILDER = ROOT / "scripts/build_generalization_fixture.py"
PIN = ROOT / "configs/evaluation/doi-telework-v1.pin.json"


def _records(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _authored() -> list[dict[str, Any]]:
    loaded: list[dict[str, Any]] = json.loads(
        (BENEFITS / "questions.json").read_text(encoding="utf-8")
    )
    return loaded


def _build(
    source_dir: Path, output_dir: Path, dataset: str = "doi_telework_v1"
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(BUILDER),
            "--dataset",
            dataset,
            "--source-dir",
            str(source_dir),
            "--output-dir",
            str(output_dir),
        ],
        cwd=output_dir.parent,
        text=True,
        capture_output=True,
    )


def test_label_queries_and_write_dataset_reproduce_benefits_fixture(
    tmp_path: Path,
) -> None:
    committed = load_dataset(BENEFITS / "manifest.json")
    queries = label_queries(committed.chunks, _authored())
    assert tuple(queries) == committed.queries
    manifest = write_dataset(
        tmp_path,
        chunks=committed.chunks,
        queries=queries,
        policy=ChunkingPolicy(),
        dataset_id=committed.manifest.dataset_id,
        corpus_id=committed.manifest.corpus_id,
        description=committed.manifest.description,
        label_provenance=committed.manifest.label_provenance,
    )
    assert manifest == committed.manifest


@pytest.mark.parametrize(
    ("labels", "message"),
    [
        ([{"page": 0, "grade": 3, "quote": "not in the source"}], "exactly one"),
        (
            [
                {"page": 0, "grade": 3, "quote": "at least 30 hours per week"},
                {"page": 0, "grade": 1, "quote": "30 hours"},
            ],
            "duplicate",
        ),
    ],
)
def test_label_queries_rejects_unresolvable_labels(
    labels: list[dict[str, Any]], message: str
) -> None:
    chunks = load_dataset(BENEFITS / "manifest.json").chunks
    with pytest.raises(ValueError, match=message):
        label_queries(chunks, [{**_authored()[0], "labels": labels}])


def test_builder_reproduces_the_frozen_dataset_and_pin(tmp_path: Path) -> None:
    target = tmp_path / "rebuilt dataset"
    result = _build(TELEWORK, target)
    assert result.returncode == 0, result.stdout + result.stderr
    rebuilt = load_dataset(target / "manifest.json")
    assert rebuilt == load_dataset(TELEWORK / "manifest.json")
    DatasetPin.model_validate(read_json(PIN)).verify(rebuilt.manifest)
    assert len(rebuilt.chunks) == 65
    assert {c.page for c in rebuilt.chunks} == set(range(12))
    assert {c.doc_id for c in rebuilt.chunks} == {"f024bd743f46207b"}
    held_out = Counter(q.category for q in rebuilt.queries if q.split == "test")
    assert held_out == {
        "exact_term": 6,
        "semantic": 6,
        "acronym": 4,
        "exception": 6,
        "ambiguous": 4,
        "no_answer": 4,
    }
    assert rebuilt.manifest.split_counts == {"dev": 3, "test": 30}


@pytest.mark.parametrize(
    ("dataset", "pin", "counts"),
    [
        ("irs_p526_v1", "irs-p526-v1", {"dev": 85, "test": 17}),
        ("faa_ac107_v1", "faa-ac107-v1", {"dev": 2, "test": 30}),
        ("irs_p503_v1", "irs-p503-v1", {"dev": 1, "test": 39}),
    ],
)
def test_builder_reproduces_the_answer_stage_datasets(
    tmp_path: Path, dataset: str, pin: str, counts: dict[str, int]
) -> None:
    fixture = ROOT / "tests/fixtures/evaluation" / dataset
    target = tmp_path / "rebuilt"
    result = _build(fixture, target, dataset)
    assert result.returncode == 0, result.stdout + result.stderr
    rebuilt = load_dataset(target / "manifest.json")
    assert rebuilt == load_dataset(fixture / "manifest.json")
    pin_path = ROOT / f"configs/evaluation/{pin}.pin.json"
    DatasetPin.model_validate(read_json(pin_path)).verify(rebuilt.manifest)
    assert rebuilt.manifest.split_counts == counts


def test_builder_writes_validated_dataset_from_staged_questions(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source"
    source.mkdir()
    shutil.copy(TELEWORK / "doi-pb-25-01-telework-policy.pdf", source)
    staged = {
        "category": "exact_term",
        "answerable": True,
        "expected_answer": "Wiring check.",
        "labels": [{"page": 0, "grade": 3, "quote": "PERSONNEL BULLETIN NO: 25-01"}],
    }
    questions = [
        {
            **staged,
            "query_id": f"wiring-{split}",
            "group_id": f"wiring-{split}",
            "query": f"{split} wiring?",
            "split": split,
        }
        for split in ("dev", "test")
    ]
    (source / "questions.json").write_text(json.dumps(questions), encoding="utf-8")
    target = tmp_path / "dataset"
    result = _build(source, target)
    assert result.returncode == 0, result.stdout + result.stderr
    dataset = load_dataset(target / "manifest.json")
    assert dataset.manifest.split_counts == {"dev": 1, "test": 1}
    assert _records(target / "chunks.jsonl") == _records(TELEWORK / "chunks.jsonl")


def test_builder_rejects_a_modified_source_pdf(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    pdf = source / "doi-pb-25-01-telework-policy.pdf"
    pdf.write_bytes((TELEWORK / pdf.name).read_bytes() + b"\n")
    result = _build(source, tmp_path / "out")
    assert result.returncode != 0
    assert "SHA-256" in result.stderr
