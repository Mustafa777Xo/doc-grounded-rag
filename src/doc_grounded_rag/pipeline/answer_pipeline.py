"""Retrieve and answer a question or a newline-delimited file of questions."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

from doc_grounded_rag.config import Settings
from doc_grounded_rag.generate import AnswerStyle
from doc_grounded_rag.health import readiness
from doc_grounded_rag.logging import run_scope
from doc_grounded_rag.pipeline.answer_service import AnswerReport, answer_retrieval
from doc_grounded_rag.pipeline.retrieval_service import RetrievalService


@run_scope()
def main(argv: Sequence[str] | None = None, *, stdout: TextIO | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--query")
    source.add_argument("--batch", type=Path, help="UTF-8 file, one question per line")
    parser.add_argument("--index", type=Path)
    parser.add_argument("--collection")
    parser.add_argument("--model")
    parser.add_argument("--port", type=int)
    parser.add_argument(
        "--style", choices=list(AnswerStyle), default=AnswerStyle.CONCISE
    )
    args = parser.parse_args(argv)
    output = stdout or sys.stdout
    try:
        values = dict(
            vector_index_path=args.index,
            vector_collection_name=args.collection,
            generation_model=args.model,
            generation_port=args.port,
        )
        settings = Settings(
            docs_dir=Path("."), **{k: v for k, v in values.items() if v is not None}
        )
        questions = (
            [args.query]
            if args.batch is None
            else [
                q
                for q in args.batch.read_text(encoding="utf-8-sig").splitlines()
                if q.strip()
            ]
        )
        if not questions:
            raise ValueError("Batch file contains no questions.")
        retrieval = RetrievalService(settings)
    except (ValueError, OSError) as exc:
        report = AnswerReport.failure(
            "input", args.query or "", args.model or "", "configuration", exc
        )
        print(json.dumps(report.to_dict()), file=output)
        return 1
    failed = False
    unavailable = {}
    if args.batch is not None:
        # The answer CLI emits to stdout and has no artifact-storage dependency.
        components = readiness(settings, None)["components"]
        unavailable = {
            k: v["detail"]
            for k, v in components.items()
            if k != "storage"
            and not v["ready"]
            and not (
                k == "reranker"
                and settings.reranker_fallback_on_unavailable
                and settings.profile != "demo"
            )
        }
    for index, question in enumerate(questions, 1):
        query_id = f"q{index}"
        try:
            if unavailable:
                stage = next(iter(unavailable))
                report = AnswerReport.failure(
                    query_id,
                    question,
                    settings.generation_model,
                    stage,
                    ValueError(unavailable[stage]),
                )
                print(json.dumps(report.to_dict()), file=output, flush=True)
                failed = True
                continue
            result = retrieval.run(query_id=query_id, text=question)
            report = answer_retrieval(result, settings, style=AnswerStyle(args.style))
        except Exception as exc:
            report = AnswerReport.failure(
                query_id,
                question,
                settings.generation_model,
                getattr(exc, "stage", "retrieval"),
                exc,
            )
        print(json.dumps(report.to_dict(), allow_nan=False), file=output, flush=True)
        failed |= report.failed
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
