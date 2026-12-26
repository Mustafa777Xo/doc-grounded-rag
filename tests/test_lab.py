from __future__ import annotations

import json
import logging
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts.retrieval import RetrievalMode
from doc_grounded_rag.embed import HashEmbeddingProvider
from doc_grounded_rag.eval.answer_metrics import AnswerScores
from doc_grounded_rag.eval.dataset import DatasetPin
from doc_grounded_rag.eval.quality_report import Baseline, Case, QualityReport
from doc_grounded_rag.lab.server import make_server
from doc_grounded_rag.lab.service import (
    AssessmentRequest,
    LabService,
    ReviewRequest,
    RunRequest,
)
from doc_grounded_rag.pipeline.embed_index_pipeline import build_embed_index_pipeline
from doc_grounded_rag.rerank import CrossEncoderReranker
from doc_grounded_rag.rerank.cross_encoder import PairScore

FIXTURE = Path(__file__).parent / "fixtures/evaluation/benefits_v1"


class FakeScorer:
    def score(self, pairs: Sequence[tuple[str, str]]) -> tuple[PairScore, ...]:
        return tuple(PairScore(float("30 hours" in text), 30) for _, text in pairs)


@pytest.fixture
def lab(tmp_path: Path) -> LabService:
    settings = Settings(  # type: ignore[call-arg]
        docs_dir=tmp_path,
        vector_index_path=tmp_path / "lab.sqlite",
        vector_collection_name="lab",
        _env_file=None,
    )
    build_embed_index_pipeline(
        index_path=settings.vector_index_path,
        collection_name="lab",
        provider=HashEmbeddingProvider(dim=8),
        logger=logging.Logger("lab-test"),
    ).run(FIXTURE / "chunks.jsonl")
    return LabService(
        FIXTURE / "manifest.json",
        settings,
        tmp_path / "records",
        provider_factory=lambda: HashEmbeddingProvider(dim=8),
        reranker=CrossEncoderReranker(settings, scorer_factory=FakeScorer),
    )


def test_partial_request_keeps_configured_channel_and_rerank_budgets(
    lab: LabService,
) -> None:
    lab.settings = lab.settings.model_copy(
        update={"dense_top_k": 10, "keyword_top_k": 5, "rerank_candidate_count": 15}
    )
    report = lab.run(
        RunRequest(query="benefits", modes=[RetrievalMode.HYBRID], final_result_count=3)
    )
    settings = report["settings"]
    assert (settings["dense_top_k"], settings["keyword_top_k"]) == (10, 5)
    assert settings["rerank_candidate_count"] == 15
    assert len(report["rows"][0]["result"]["candidates"]) == 3


def test_compare_preserves_sources_versions_and_index(lab: LabService) -> None:
    before = lab.settings.vector_index_path.read_bytes()
    report = lab.run(
        RunRequest(query=lab.dataset.queries[0].query, modes=list(RetrievalMode))
    )
    assert len(report["rows"]) == 4
    assert all(row["metrics"] is not None for row in report["rows"])
    assert all(row["error"] is None for row in report["rows"])
    assert report["label"]["query_id"] == "benefits-01"
    assert report["injected_components"] is True
    assert len(report["index_sha256"]) == 64
    assert report["manifest"]["queries_sha256"]
    assert report["environment"]["rag_source_sha256"]
    sources = {c.chunk_id: c.to_dict() for c in lab.dataset.chunks}
    for row in report["rows"]:
        for candidate in row["result"]["candidates"]:
            assert candidate["chunk"] == sources[candidate["chunk"]["chunk_id"]]
    assert lab.settings.vector_index_path.read_bytes() == before
    assert lab.records("runs")[0]["id"] == report["id"]


def test_record_answer_abstention_from_empty_budget(lab: LabService) -> None:
    lab.settings.generation_evidence_tokens = 0
    run = lab.run(
        RunRequest(
            query=lab.dataset.queries[0].query,
            modes=[RetrievalMode.KEYWORD],
            generate_answer=True,
        )
    )
    assert run["generation"]["reason"] == "empty_context"
    assert run["rows"][0]["result"]["candidates"]
    assert lab.records("runs")[0]["generation"] == run["generation"]


@pytest.mark.parametrize("query_index", [None, 14, 15, 26])
def test_custom_and_no_answer_queries_have_no_metrics(
    lab: LabService, query_index: int | None
) -> None:
    query = (
        "An edited custom question"
        if query_index is None
        else lab.dataset.queries[query_index].query
    )
    report = lab.run(RunRequest(query=query, modes=[RetrievalMode.KEYWORD]))
    assert report["rows"][0]["metrics"] is None
    assert report["rows"][0]["error"] is None
    assert (report["label"] is None) == (query_index is None)


def test_review_is_append_only_and_survives_restart(
    lab: LabService, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Coarse clocks can assign both saves the same timestamp. UUIDs deliberately
    # sort in the opposite order so the test cannot pass by chance.
    monkeypatch.setattr(
        "doc_grounded_rag.lab.service.now", lambda: "2026-10-14T06:00:00+00:00"
    )
    ids = iter([UUID(int=2), UUID(int=1)])
    monkeypatch.setattr("doc_grounded_rag.lab.service.uuid4", lambda: next(ids))
    before = (FIXTURE / "queries.jsonl").read_bytes()
    request = ReviewRequest(
        query_id="benefits-01",
        dataset_sha256=lab.dataset_hash,
        review_status="changes_requested",
        reviewer="Manual tester",
        notes="Check whether a relevant passage is missing.",
    )
    first = lab.review(request)
    second = lab.review(request.model_copy(update={"review_status": "accepted"}))
    restarted = LabService(FIXTURE / "manifest.json", lab.settings, lab.storage)
    assert [r["id"] for r in restarted.bootstrap()["reviews"]] == [
        first["id"],
        second["id"],
    ]
    assert (FIXTURE / "queries.jsonl").read_bytes() == before
    assert restarted.dataset.manifest.label_provenance.endswith("human review pending.")
    with pytest.raises(ValueError, match="Dataset changed"):
        lab.review(request.model_copy(update={"dataset_sha256": "stale"}))
    with pytest.raises(ValueError, match="Unknown query"):
        lab.review(request.model_copy(update={"query_id": "unknown"}))


@pytest.mark.parametrize("kind", ["reviews", "assessments", "runs"])
def test_saved_order_survives_restart_clock_changes_and_legacy_records(
    lab: LabService, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    timestamps = iter(
        [
            "2026-10-14T06:00:02+00:00",
            "2026-10-14T06:00:01+00:00",
            "2026-10-14T06:00:00+00:00",
        ]
    )
    monkeypatch.setattr("doc_grounded_rag.lab.service.now", lambda: next(timestamps))
    legacy = lab._save(kind, {"notes": "Original event"})
    del legacy["sequence"]
    legacy_path = lab.storage / kind / f"{legacy['id']}.json"
    legacy_path.write_text(json.dumps(legacy), encoding="utf-8")
    original_bytes = legacy_path.read_bytes()

    second = lab._save(kind, {"notes": "First sequenced event"})
    restarted = LabService(FIXTURE / "manifest.json", lab.settings, lab.storage)
    third = restarted._save(kind, {"notes": "Saved after restart"})

    assert restarted.records(kind) == [legacy, second, third]
    assert second["sequence"] == 1
    assert third["sequence"] == 2
    assert legacy_path.read_bytes() == original_bytes


def test_assessment_requires_real_saved_run(lab: LabService) -> None:
    request = AssessmentRequest(
        run_id="a" * 32,
        reviewer="Tester",
        verdict="mixed",
        notes="Evidence was incomplete",
    )
    with pytest.raises(ValueError, match="Run not found"):
        lab.assess(request)
    run = lab.run(RunRequest(query="benefits", modes=[RetrievalMode.KEYWORD]))
    saved = lab.assess(request.model_copy(update={"run_id": run["id"]}))
    assert lab.bootstrap()["assessments"][0]["id"] == saved["id"]
    with pytest.raises(ValueError):
        AssessmentRequest(
            run_id="../../outside", reviewer="Tester", verdict="fail", notes="Invalid"
        )


def test_failed_save_does_not_publish_partial_record(lab: LabService) -> None:
    with pytest.raises(ValueError):
        lab._save("reviews", {"not_json": float("nan")})
    assert lab.records("reviews") == []
    assert list((lab.storage / "reviews").iterdir()) == []


def test_model_failure_remains_failure(lab: LabService) -> None:
    def missing() -> HashEmbeddingProvider:
        raise RuntimeError("Model weights unavailable")

    lab._provider_factory = missing
    report = lab.run(
        RunRequest(
            query=lab.dataset.queries[0].query,
            modes=[RetrievalMode.DENSE, RetrievalMode.KEYWORD],
        )
    )
    failed, succeeded = report["rows"]
    assert failed["metrics"] is None
    assert failed["result"] is None
    assert failed["error"]["stage"] == "dense"
    assert succeeded["error"] is None


@pytest.mark.parametrize(
    "overrides",
    [
        {"final_result_count": 21},
        {"dense_top_k": True},
        {"modes": ["dense", "dense"]},
        {"query": "  "},
        {"unexpected": "field"},
    ],
)
def test_request_validation(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        RunRequest.model_validate(
            {"query": "benefits", "modes": ["dense"], **overrides}
        )


def test_invalid_budget_relationship_and_missing_index(lab: LabService) -> None:
    with pytest.raises(ValueError, match="final_result_count"):
        lab.run(
            RunRequest(
                query="test",
                modes=[RetrievalMode.KEYWORD],
                final_result_count=10,
                rerank_candidate_count=5,
            )
        )
    lab.settings.vector_index_path = lab.storage / "missing.sqlite"
    assert lab.bootstrap()["index_ready"] is False
    assert lab.bootstrap()["queries"]
    assert not lab.settings.vector_index_path.exists()


@contextmanager
def serving(lab: LabService, tmp_path: Path, **options: Any) -> Iterator[int]:
    assets = tmp_path / "dist"
    assets.mkdir()
    (assets / "index.html").write_text("<html>Lab</html>", encoding="utf-8")
    (tmp_path / "private.txt").write_text("not served", encoding="utf-8")
    with make_server(lab, assets, 0, **options) as httpd:
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            yield httpd.server_port
        finally:
            httpd.shutdown()
            thread.join()


@pytest.fixture
def server(lab: LabService, tmp_path: Path) -> Iterator[int]:
    with serving(lab, tmp_path) as port:
        yield port


def http(
    port: int,
    method: str,
    path: str,
    body: str | bytes = "",
    headers: dict[str, str] | None = None,
) -> tuple[int, bytes]:
    connection = HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


def test_http_serves_only_assets_and_same_origin_api(server: int) -> None:
    assert http(server, "GET", "/")[0] == 200
    assert http(server, "GET", "/../private.txt")[0] == 404
    assert http(server, "GET", "/%2e%2e/private.txt")[0] == 404
    assert (
        http(server, "GET", "/api/bootstrap", headers={"Host": "attacker.invalid"})[0]
        == 403
    )
    assert (
        http(
            server,
            "GET",
            "/api/bootstrap",
            headers={"Origin": "https://attacker.invalid"},
        )[0]
        == 403
    )
    status, body = http(server, "GET", "/api/bootstrap")
    assert status == 200
    assert len(json.loads(body)["queries"]) == 28


def test_uploaded_pdf_is_queryable_and_isolated(server: int, lab: LabService) -> None:
    pdf = (FIXTURE.parents[1] / "pdfs/sample_policy.pdf").read_bytes()
    headers = {"Content-Type": "application/pdf", "X-RAG-Lab": "1"}
    upload = "/api/documents?name=Employee%20Policy.pdf"
    assert (
        http(server, "POST", upload, pdf, {**headers, "Origin": "http://example.org"})[
            0
        ]
        == 403
    )
    assert http(server, "POST", upload, b"%PDF-invalid", headers)[0] == 400
    assert (
        http(server, "POST", "/api/documents?name=..%2Fevil.pdf", pdf, headers)[0]
        == 400
    )
    status, body = http(server, "POST", upload, pdf, headers)
    assert status == 200, body
    manifest = json.loads(body)
    scope = "?document=" + manifest["document_sha256"]
    assert http(server, "POST", upload, pdf, headers) == (status, body)
    assert http(server, "GET", "/api/source.pdf" + scope) == (200, pdf)
    info = json.loads(http(server, "GET", "/api/bootstrap" + scope)[1])
    assert info["index_ready"] and not info["queries"]
    assert info["documents"] == [manifest]
    assert {c["source_file"] for c in info["chunks"]} == {"Employee Policy.pdf"}
    assert info["source_pdf_doc_id"] == info["chunks"][0]["doc_id"]
    request_headers = {"Content-Type": "application/json", "X-RAG-Lab": "1"}
    question = lab.dataset.queries[0].query
    status, body = http(
        server,
        "POST",
        "/api/run" + scope,
        json.dumps({"query": question, "modes": ["keyword"]}),
        request_headers,
    )
    assert status == 200
    run = json.loads(body)
    assert run["label"] is None and run["rows"][0]["metrics"] is None
    assert run["rows"][0]["error"] is None
    note = json.dumps(
        {
            "run_id": run["id"],
            "reviewer": "Tester",
            "verdict": "pass",
            "notes": "Matched source page",
        }
    )
    assert (
        http(server, "POST", "/api/assessment" + scope, note, request_headers)[0] == 200
    )
    assert http(server, "POST", "/api/assessment", note, request_headers)[0] == 400
    assert len(json.loads(http(server, "GET", "/api/bootstrap")[1])["queries"]) == 28
    assert not lab.records("runs")


def test_http_validates_requests_and_exports_reviews(
    server: int, lab: LabService
) -> None:
    headers = {"Content-Type": "application/json", "X-RAG-Lab": "1"}
    assert http(server, "POST", "/api/review", "{}")[0] == 403
    assert http(server, "POST", "/api/review", "{}", headers)[0] == 400
    assert http(server, "POST", "/api/review", "not-json", headers)[0] == 400
    payload = json.dumps(
        dict(
            query_id="benefits-01",
            dataset_sha256=lab.dataset_hash,
            review_status="accepted",
            reviewer="Human",
            notes="Read all source pages",
        )
    )
    assert http(server, "POST", "/api/review", payload, headers)[0] == 200
    status, body = http(server, "GET", "/api/export")
    assert status == 200
    assert json.loads(body)["reviews"][0]["reviewer"] == "Human"
    payload = json.dumps(dict(query="medical eligibility", modes=["keyword"]))
    status, body = http(server, "POST", "/api/run", payload, headers)
    assert status == 200
    assert json.loads(body)["rows"][0]["result"]["candidates"]


def test_reupload_reopens_existing_workspace_unchanged(lab: LabService) -> None:
    from doc_grounded_rag.lab.documents import UPLOAD_CHUNKING, document_folder

    pdf = (FIXTURE.parents[1] / "pdfs/sample_policy.pdf").read_bytes()
    manifest = lab.import_document("Employee Policy.pdf", pdf)
    assert manifest.chunking == UPLOAD_CHUNKING
    folder = document_folder(lab.storage / "documents", manifest.document_sha256)
    assert lab.import_document("Renamed.pdf", pdf) == manifest

    # A workspace built before chunking was versioned is reopened, not rebuilt:
    # rebuilding would change its dataset hash and hide its saved records.
    legacy = manifest.model_copy(update={"chunking": None})
    (folder / "document.json").write_text(legacy.model_dump_json(), "utf-8")
    (folder / "chunks.jsonl").write_text("legacy", "utf-8")

    assert lab.import_document("Renamed.pdf", pdf) == legacy
    assert (folder / "chunks.jsonl").read_text("utf-8") == "legacy"
    assert sorted(p.name for p in folder.parent.iterdir()) == [folder.name]


def test_bootstrap_skips_damaged_upload_manifest(server: int, lab: LabService) -> None:
    damaged = lab.storage / "documents" / ("d" * 64)
    damaged.mkdir(parents=True)
    (damaged / "document.json").write_text("{truncated", "utf-8")

    status, body = http(server, "GET", "/api/bootstrap")

    assert status == 200
    info = json.loads(body)
    assert info["documents"] == [] and len(info["queries"]) == 28


def test_evaluation_report_includes_category_summaries(
    lab: LabService, tmp_path: Path
) -> None:
    run_id = "a" * 32

    def case(query_id: str, category: str, outcome: str, answered: bool) -> Case:
        return Case(
            query_id=query_id,
            category=category,
            question="Question?",
            expected="Reference.",
            observed="Observed.",
            scores=AnswerScores(
                outcome=outcome,
                reference_f1=0.5 if answered else None,
                evidence_completeness=1.0 if answered else None,
                claims=int(answered),
                uncited_claims=0,
                unsupported_claims=0,
                off_label_claims=0,
            ),
            retrieval={
                "precision_at_k": 0.2,
                "recall_at_k": 1.0,
                "reciprocal_rank": 1.0,
                "ndcg_at_k": 1.0,
            }
            if answered
            else None,
            missed_chunks=[],
            finding=None,
            proposed_claims=int(answered),
            proposed_unsupported=0,
        )

    report = QualityReport(
        baseline=Baseline(
            schema_version="quality_baseline.v1",
            run_id=run_id,
            dataset_pin=DatasetPin(
                schema_version="evaluation_dataset_pin.v1",
                dataset_id="example.v1",
                manifest_sha256="0" * 64,
            ),
            selected_queries_sha256="0" * 64,
            split="test",
            mode="hybrid_rerank",
            k=5,
            metrics={"mrr": 1.0},
            injected=True,
        ),
        created_at="2026-12-26T00:00:00+00:00",
        cases=[
            case("q1", "exception", "answered", True),
            case("q2", "no_answer", "correct_abstention", False),
        ],
    )
    folder = tmp_path / "runs" / run_id
    folder.mkdir(parents=True)
    (folder / "report.json").write_text(report.model_dump_json(), encoding="utf-8")
    with serving(lab, tmp_path, evaluation_runs=tmp_path / "runs") as port:
        assert json.loads(http(port, "GET", "/api/evaluations")[1]) == [run_id]
        status, body = http(port, "GET", f"/api/evaluations/{run_id}")
    payload = json.loads(body)
    assert status == 200
    assert [c["category"] for c in payload["report"]["cases"]] == [
        "exception",
        "no_answer",
    ]
    categories = payload["categories"]
    assert list(categories) == ["exception", "no_answer"]
    assert categories["exception"]["questions"] == 1
    assert categories["exception"]["mrr"] == 1.0
    assert categories["no_answer"]["correct_abstentions"] == 1
    assert categories["no_answer"]["mrr"] is None
