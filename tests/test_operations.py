import json
from pathlib import Path
from threading import Event
from typing import Any

import pytest

from doc_grounded_rag import health, ops
from doc_grounded_rag.config import Settings
from doc_grounded_rag.deadlines import bounded


def test_demo_profile_cannot_silently_fall_back(tmp_path: Path) -> None:
    settings = Settings(
        docs_dir=tmp_path, profile="demo", reranker_fallback_on_unavailable=True
    )
    assert not settings.reranker_fallback_on_unavailable


def test_missing_index_is_reported_and_never_created(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings(docs_dir=tmp_path, vector_index_path=tmp_path / "absent.sqlite")
    monkeypatch.setattr(health, "_cache", lambda *a, **kw: "cached")
    monkeypatch.setattr(health, "_generator", lambda s: "available")
    result = health.readiness(settings, tmp_path / "runs")
    assert result["status"] == "failed"
    assert not result["components"]["index"]["ready"]
    assert not settings.vector_index_path.exists()
    with pytest.raises(ValueError, match="index"):
        health.require_ready(result)
    monkeypatch.setattr(health, "_index", lambda s: "indexed")
    assert health.readiness(settings, tmp_path)["status"] == "ready"

    def offline(_: Settings) -> str:
        raise ConnectionRefusedError("server offline")

    monkeypatch.setattr(health, "_generator", offline)
    degraded = health.readiness(settings, tmp_path)
    assert degraded["status"] == "degraded"
    assert (
        degraded["components"]["index"]["ready"]
        and not degraded["components"]["generator"]["ready"]
    )


def test_stalled_native_stage_times_out_and_holds_its_lane() -> None:
    release = Event()
    try:
        with pytest.raises(TimeoutError, match="exceeded"):
            bounded("dense", 0.05, release.wait)
        with pytest.raises(TimeoutError, match="busy"):
            bounded("dense", 0.05, lambda: 1)
    finally:
        release.set()
    assert bounded("dense", 2, lambda: 42) == 42


def test_prefetch_downloads_only_the_configured_pinned_files(tmp_path: Path) -> None:
    settings = Settings(
        docs_dir=tmp_path, embedding_model="org/embed", embedding_model_revision="e1"
    )
    calls: list[dict[str, Any]] = []

    def download(**kwargs: Any) -> str:
        calls.append(kwargs)
        return f"cache/{kwargs['repo_id']}"

    models = health.prefetch(settings, download)

    assert [(c["repo_id"], c["revision"]) for c in calls] == [
        ("org/embed", "e1"),
        (settings.reranker_model, settings.reranker_model_revision),
    ]
    assert calls[0]["allow_patterns"] == list(health.EMBEDDING_FILES)
    assert calls[1]["allow_patterns"] == list(health.RERANKER_FILES)
    assert models[0] == {
        "model_id": "org/embed",
        "revision": "e1",
        "path": "cache/org/embed",
    }


def test_prefetch_command_reports_models_and_failures(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        ops, "prefetch", lambda settings: [{"model_id": "m", "revision": "r"}]
    )
    assert ops.main(["prefetch"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "ready"
    assert report["models"] == [{"model_id": "m", "revision": "r"}]

    def offline(settings: Settings) -> list[dict[str, str]]:
        raise OSError("hub unreachable")

    monkeypatch.setattr(ops, "prefetch", offline)
    assert ops.main(["prefetch"]) == 1
    failure = json.loads(capsys.readouterr().out)
    assert failure["status"] == "failed"
    assert "hub unreachable" in failure["error"]
