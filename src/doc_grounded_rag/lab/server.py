"""Serve the built playground and a same-origin API on loopback only."""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import re
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, cast
from urllib.parse import parse_qs, unquote, urlsplit

from doc_grounded_rag.config import Settings
from doc_grounded_rag.eval.quality_report import (
    Baseline,
    QualityReport,
    by_category,
    compare,
)
from doc_grounded_rag.health import readiness
from doc_grounded_rag.lab.documents import (
    MAX_PDF_BYTES,
    document_folder,
    list_documents,
)
from doc_grounded_rag.lab.service import (
    AssessmentRequest,
    LabService,
    ReviewRequest,
    RunRequest,
)


def make_server(
    service: LabService,
    assets: Path,
    port: int,
    *,
    source_pdf: Path | None = None,
    evaluation_runs: Path = Path("eval/runs"),
) -> HTTPServer:
    root = assets.resolve()
    runs = evaluation_runs.resolve()
    documents = service.storage / "documents"

    @lru_cache(maxsize=1)
    def uploaded(document_id: str) -> LabService:
        return service.document_workspace(document_folder(documents, document_id))

    def run_file(run_id: str, name: str) -> Path:
        if not re.fullmatch("[0-9a-f]{32}", run_id):
            raise ValueError("Invalid evaluation run ID")
        path = (runs / run_id / name).resolve()
        if not path.is_relative_to(runs) or not path.is_file():
            raise FileNotFoundError("Evaluation artifact unavailable")
        return path

    pdf_bytes = source_pdf.read_bytes() if source_pdf is not None else None
    pdf_doc_id = (
        hashlib.sha256(pdf_bytes).hexdigest()[:16] if pdf_bytes is not None else None
    )
    if pdf_bytes is not None and (
        not pdf_bytes.startswith(b"%PDF-")
        or not any(c.doc_id == pdf_doc_id for c in service.dataset.chunks)
    ):
        raise ValueError("The source PDF must match a document in the lab corpus")

    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, data: Any) -> None:
            self._send(
                status,
                json.dumps(data, allow_nan=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )

        def _local(self) -> bool:
            port = cast(HTTPServer, self.server).server_port
            hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
            origin = self.headers.get("Origin")
            if self.headers.get("Host") not in hosts or (
                origin is not None and origin not in {f"http://{h}" for h in hosts}
            ):
                self._forbidden("Use the local playground origin")
                return False
            return True

        def _forbidden(self, message: str) -> None:
            # An unread small POST can reset a Windows socket before its 403 arrives.
            length = self.headers.get("Content-Length", "")
            if self.command == "POST" and length.isdecimal() and len(length) <= 5:
                size = int(length)
                if size <= 65536:
                    self.rfile.read(size)
            self._json(403, {"error": message})

        def do_GET(self) -> None:
            if not self._local():
                return
            route = urlsplit(self.path).path
            try:
                params = parse_qs(urlsplit(self.path).query, keep_blank_values=True)
                document_id = params["document"][0] if "document" in params else None
                workspace = (
                    uploaded(document_id) if document_id is not None else service
                )
                if route == "/api/bootstrap":
                    self._json(
                        200,
                        {
                            **workspace.bootstrap(),
                            "source_pdf_doc_id": document_id[:16]
                            if document_id
                            else pdf_doc_id,
                            "documents": [
                                m.model_dump() for m in list_documents(documents)
                            ],
                        },
                    )
                elif route == "/api/health":
                    health = readiness(workspace.settings, workspace.storage)
                    self._json(200 if health["status"] == "ready" else 503, health)
                elif route == "/api/source.pdf" and document_id:
                    pdf = (
                        workspace.storage
                        / "source"
                        / workspace.dataset.manifest.dataset_id
                    )
                    self._send(200, pdf.read_bytes(), "application/pdf")
                elif route == "/api/source.pdf" and pdf_bytes is not None:
                    self._send(200, pdf_bytes, "application/pdf")
                elif route == "/api/evaluations":
                    directories = sorted(
                        (
                            p
                            for p in runs.glob("*")
                            if re.fullmatch("[0-9a-f]{32}", p.name) and p.is_dir()
                        ),
                        key=lambda p: p.stat().st_mtime_ns,
                        reverse=True,
                    )
                    self._json(200, [p.name for p in directories])
                elif route.startswith("/api/evaluations/"):
                    run_id = route.removeprefix("/api/evaluations/")
                    report = QualityReport.model_validate_json(
                        run_file(run_id, "report.json").read_bytes()
                    )
                    params = parse_qs(urlsplit(self.path).query)
                    baseline = None
                    regressions = None
                    if "baseline" in params:
                        baseline = Baseline.model_validate_json(
                            run_file(
                                params["baseline"][0], "baseline.json"
                            ).read_bytes()
                        )
                        regressions = compare(baseline, report.baseline)
                    self._json(
                        200,
                        {
                            "report": report.model_dump(mode="json"),
                            "categories": by_category(report.cases),
                            "baseline": baseline.model_dump() if baseline else None,
                            "regressions": regressions,
                        },
                    )
                elif route == "/api/export":
                    self._json(
                        200,
                        {
                            "schema_version": "lab_review_export.v1",
                            "manifest": workspace.dataset.manifest.model_dump(),
                            "dataset_sha256": workspace.dataset_hash,
                            "reviews": workspace.records("reviews"),
                            "assessments": workspace.records("assessments"),
                        },
                    )
                else:
                    path = (root / unquote(route).lstrip("/")).resolve()
                    if path == root:
                        path = root / "index.html"
                    if not path.is_relative_to(root) or not path.is_file():
                        self._json(404, {"error": "Not found; build the UI first"})
                        return
                    mime = mimetypes.guess_type(path.name)[0]
                    if path.suffix == ".js":
                        mime = "text/javascript"
                    self._send(
                        200, path.read_bytes(), mime or "application/octet-stream"
                    )
            except FileNotFoundError as exc:
                self._json(404, {"error": str(exc)})
            except ValueError as exc:
                self._json(400, {"error": str(exc)})
            except Exception as exc:
                self._json(500, {"error": str(exc)})

        def do_POST(self) -> None:
            if not self._local():
                return
            url = urlsplit(self.path)
            importing = url.path == "/api/documents"
            expected = "application/pdf" if importing else "application/json"
            if (
                self.headers.get("X-RAG-Lab") != "1"
                or self.headers.get_content_type() != expected
            ):
                self._forbidden("Expected a same-origin playground request")
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                params = parse_qs(url.query, keep_blank_values=True)
                if importing:
                    if not 0 < length <= MAX_PDF_BYTES:
                        self._json(413, {"error": "Choose a PDF up to 25 MiB."})
                        return
                    content = self.rfile.read(length)
                    if len(content) != length:
                        raise ValueError("Incomplete PDF upload. Try again.")
                    result = service.import_document(
                        params.get("name", [""])[0], content
                    ).model_dump()
                    self._json(200, result)
                    return
                if not 0 < length <= 65536:
                    raise ValueError("Request must contain 1 to 65536 bytes")
                payload = self.rfile.read(length)
                workspace = (
                    uploaded(params["document"][0]) if "document" in params else service
                )
                if url.path == "/api/run":
                    result = workspace.run(RunRequest.model_validate_json(payload))
                elif url.path == "/api/review":
                    result = workspace.review(
                        ReviewRequest.model_validate_json(payload)
                    )
                elif url.path == "/api/assessment":
                    result = workspace.assess(
                        AssessmentRequest.model_validate_json(payload)
                    )
                else:
                    self._json(404, {"error": "Unknown endpoint"})
                    return
                self._json(200, result)
            except (ValueError, OSError) as exc:
                self._json(400, {"error": str(exc)})
            except Exception as exc:
                self._json(500, {"error": str(exc)})

    # Serial requests avoid concurrent CPU inference and conflicting review writes.
    return HTTPServer(("127.0.0.1", port), Handler)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--assets", type=Path, default=Path("lab/dist"))
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("tests/fixtures/evaluation/benefits_v1/manifest.json"),
    )
    parser.add_argument("--index", type=Path, default=Path("data/eval/benefits.sqlite"))
    parser.add_argument("--collection", default="benefits-v1")
    parser.add_argument("--storage", type=Path, default=Path("data/lab"))
    parser.add_argument("--evaluation-runs", type=Path, default=Path("eval/runs"))
    parser.add_argument(
        "--source-pdf", type=Path, help="Local corpus PDF to open at the cited page"
    )
    args = parser.parse_args()
    if not (args.assets / "index.html").is_file():
        parser.error("Build the playground: python scripts/dev.py lab-build")
    service = LabService(
        args.manifest,
        Settings(
            docs_dir=Path("."),
            vector_index_path=args.index,
            vector_collection_name=args.collection,
            reranker_fallback_on_unavailable=False,
        ),
        args.storage,
    )
    with make_server(
        service,
        args.assets,
        args.port,
        source_pdf=args.source_pdf,
        evaluation_runs=args.evaluation_runs,
    ) as server:
        print(f"RAG Lab: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
