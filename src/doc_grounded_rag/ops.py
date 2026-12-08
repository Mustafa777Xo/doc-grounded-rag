"""Prefetch pinned models, inspect readiness and run the release demonstration."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from time import perf_counter
from typing import Any

from doc_grounded_rag.config import Settings
from doc_grounded_rag.eval.quality_report import Baseline, compare
from doc_grounded_rag.eval.retrieval_metrics import percentile
from doc_grounded_rag.health import prefetch, readiness
from doc_grounded_rag.logging import current_run_id, run_scope

BASELINE = Path("configs/evaluation/benefits-qwen-dev-quality.baseline.json")


@run_scope()
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "prefetch", help="Download the pinned embedding and reranker models."
    )
    health = commands.add_parser("health")
    demo = commands.add_parser("demo")
    for cmd in (health, demo):
        cmd.add_argument(
            "--index", type=Path, default=Path("data/eval/benefits.sqlite")
        )
        cmd.add_argument("--collection", default="benefits-v1")
        cmd.add_argument("--storage", type=Path, default=Path("eval/runs"))
        cmd.add_argument("--port", type=int)
    demo.add_argument("--model-file", required=True, type=Path)
    demo.add_argument("--runtime-version", required=True)
    demo.add_argument(
        "--timeout", type=int, default=900, help="Hard wall-clock limit in seconds"
    )
    args = parser.parse_args(argv)
    try:
        if args.command == "prefetch":
            models = prefetch(Settings(docs_dir=Path(".")))
            print(
                json.dumps(
                    {"run_id": current_run_id(), "status": "ready", "models": models}
                )
            )
            return 0
        overrides: dict[str, Any] = (
            {"generation_port": args.port} if args.port is not None else {}
        )
        if args.command == "demo":
            overrides["profile"] = "demo"
        settings = Settings(
            docs_dir=Path("."),
            vector_index_path=args.index,
            vector_collection_name=args.collection,
            **overrides,
        )
        if args.command == "health":
            report = readiness(settings, args.storage)
            print(json.dumps(report))
            return int(report["status"] != "ready")
        if args.timeout <= 0:
            raise ValueError("Demo timeout must be positive")
        baseline = Baseline.model_validate_json(BASELINE.read_bytes())
        started = perf_counter()
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "doc_grounded_rag.pipeline.evaluation_pipeline",
                "run",
                "--manifest",
                "tests/fixtures/evaluation/benefits_v1/manifest.json",
                "--dataset-pin",
                "configs/evaluation/benefits-v1.pin.json",
                "--index",
                str(args.index),
                "--collection",
                args.collection,
                "--model-file",
                str(args.model_file),
                "--runtime-version",
                args.runtime_version,
                "--runs",
                str(args.storage),
            ],
            env={
                **os.environ,
                "PROFILE": "demo",
                "GENERATION_PORT": str(settings.generation_port),
            },
            stdout=subprocess.PIPE,
            text=True,
            timeout=args.timeout,
            check=False,
        )
        if not completed.stdout.strip():
            raise ValueError(
                "Evaluation did not produce a run. Inspect preflight errors on stderr."
            )
        result = json.loads(completed.stdout.strip().splitlines()[-1])
        folder = Path(result["run"])
        candidate = Baseline.model_validate_json(
            (folder / "baseline.json").read_bytes()
        )
        regressions = compare(baseline, candidate)
        answers = json.loads((folder / "answers.json").read_bytes())
        retrieval = json.loads((folder / "retrieval.json").read_bytes())
        search_ms = {
            r["query"]["query_id"]: r["latency_ms"]
            for r in retrieval["per_query"]
            if r["mode"] == candidate.mode
        }
        latencies = [
            row["generation"]["latency_ms"] + search_ms[row["query_id"]]
            for row in answers
        ]
        output = {
            "schema_version": "demo.v1",
            "run_id": candidate.run_id,
            "status": "failed" if completed.returncode or regressions else "passed",
            "profile": settings.profile,
            "artifact_dir": str(folder),
            "regressions": regressions,
            "questions": len(answers),
            "duration_ms": round((perf_counter() - started) * 1000, 1),
            "query_p50_ms": percentile(latencies, 0.5),
            "query_p95_ms": percentile(latencies, 0.95),
            "metrics": candidate.metrics,
            "examples": [
                {"query_id": row["query_id"], "answer": row["generation"]["answer"]}
                for row in answers
                if row["query_id"] in {"benefits-02", "benefits-14", "benefits-16"}
            ],
        }
        (folder / "demo.json").write_text(
            json.dumps(output, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(output))
        return int(output["status"] != "passed")
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        print(
            json.dumps(
                {"run_id": current_run_id(), "status": "failed", "error": str(exc)}
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
