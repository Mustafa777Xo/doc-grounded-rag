from __future__ import annotations

import hashlib
import os
import shutil
import socket
import sys
from pathlib import Path

import pytest
import start

from doc_grounded_rag.config import Settings

FAKE_SERVER = """
import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"data": [{"id": "rag-local"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

HTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
"""


def _archive(tmp_path: Path, sha256: str | None = None) -> start.Archive:
    source = tmp_path / "source" / "tool-1.0"
    source.mkdir(parents=True)
    (source / "program").write_text("run", encoding="utf-8")
    packed = Path(
        shutil.make_archive(str(tmp_path / "tool"), "gztar", tmp_path / "source")
    )
    digest = hashlib.sha256(packed.read_bytes()).hexdigest()
    return start.Archive(packed.as_uri(), sha256 or digest, "tool", "tool-1.0")


def _settings(port: int) -> Settings:
    return Settings(
        docs_dir=Path("."), generation_port=port, generation_model="rag-local"
    )


@pytest.fixture
def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def test_install_downloads_once_and_then_works_offline(tmp_path: Path) -> None:
    archive = _archive(tmp_path)
    tools = tmp_path / "tools"

    programs = start.install(archive, tools)
    assert (programs / "program").read_text(encoding="utf-8") == "run"

    (tmp_path / "tool.tar.gz").unlink()
    assert start.install(archive, tools) == programs
    assert [path.name for path in tools.iterdir()] == ["tool"]


def test_install_rejects_a_changed_download(tmp_path: Path) -> None:
    tools = tmp_path / "tools"
    with pytest.raises(RuntimeError, match="pinned checksum"):
        start.install(_archive(tmp_path, sha256="0" * 64), tools)
    assert list(tools.iterdir()) == []


def test_downloads_try_ipv4_first_and_keep_ipv6(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ipv6 = (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("::1", 443, 0, 0))
    ipv4 = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: [ipv6, ipv4])

    start.try_ipv4_first()

    assert socket.getaddrinfo("example.test", 443) == [ipv4, ipv6]


def test_ui_is_rebuilt_only_after_its_source_changes(tmp_path: Path) -> None:
    source = tmp_path / "src" / "main.tsx"
    built = tmp_path / "dist" / "index.html"
    for path in (source, built):
        path.parent.mkdir()
    source.touch()
    assert start.ui_outdated(tmp_path)

    built.touch()
    os.utime(source, (1000, 1000))
    os.utime(built, (2000, 2000))
    assert not start.ui_outdated(tmp_path)

    os.utime(source, (3000, 3000))
    assert start.ui_outdated(tmp_path)


def test_answer_server_runs_only_while_the_app_is_open(
    tmp_path: Path, free_port: int
) -> None:
    command = [sys.executable, "-c", FAKE_SERVER, str(free_port)]
    settings = _settings(free_port)

    with start.answer_server(command, settings, tmp_path / "server.log"):
        assert start.component_ready(settings, "generator")
        with pytest.raises(RuntimeError, match="already in use"):
            start.require_free_port(free_port, "")

    start.require_free_port(free_port, "")


def test_answer_server_failure_points_to_its_log(
    tmp_path: Path, free_port: int
) -> None:
    log = tmp_path / "server.log"
    command = [sys.executable, "-c", "raise SystemExit('out of memory')"]

    with pytest.raises(RuntimeError, match="did not start") as error:
        with start.answer_server(command, _settings(free_port), log):
            pytest.fail("The app must not open without its answer model")

    assert str(log) in str(error.value)
    assert "out of memory" in log.read_text(encoding="utf-8")
