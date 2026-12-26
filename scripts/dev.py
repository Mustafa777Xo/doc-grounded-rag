"""Portable development tasks. Run with uv run --locked --extra dev python."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_python(*args: str, capture: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, *args],
        cwd=ROOT,
        check=True,
        text=True,
        encoding="utf-8",
        capture_output=capture,
    )


def run_module(*args: str, capture: bool = False) -> subprocess.CompletedProcess[str]:
    return run_python("-m", *args, capture=capture)


def setup() -> None:
    """Create local defaults without replacing an existing configuration."""
    try:
        with (ROOT / ".env").open("x", encoding="utf-8", newline="\n") as destination:
            with (ROOT / ".env.example").open(encoding="utf-8") as source:
                shutil.copyfileobj(source, destination)
    except FileExistsError:
        pass
    (ROOT / "data" / "pdfs").mkdir(parents=True, exist_ok=True)
    print(f"Development configuration ready in {ROOT}")


def static_checks() -> None:
    run_module("ruff", "check", ".")
    run_module("ruff", "format", "--check", ".")
    run_module(
        "mypy",
        "src/",
        "tests/",
        "scripts/dev.py",
        "scripts/build_eval_fixture.py",
        "scripts/build_generalization_fixture.py",
        "scripts/tune_retrieval.py",
        "scripts/compare_host_profiles.py",
        "scripts/validate_host_profile.py",
    )


def check() -> None:
    static_checks()
    run_module(
        "pytest",
        "--cov=doc_grounded_rag",
        "--cov-report=term-missing",
        "--cov-fail-under=60",
    )


def feedback(base: str) -> None:
    """Select behavioral regressions for the changed areas, or use the whole suite."""
    static_checks()
    changes = (
        subprocess.run(
            ["git", "diff", "--name-only", base, "HEAD", "--"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        if len(base) == 40 and all(c in "0123456789abcdef" for c in base)
        else None
    )
    paths = changes.stdout.splitlines() if changes and changes.returncode == 0 else []
    groups = {
        "src/doc_grounded_rag/generate/": [
            "tests/test_answer_pipeline.py",
            "tests/test_llm_client.py",
            "tests/test_quality_evaluation.py",
        ],
        "src/doc_grounded_rag/eval/": [
            "tests/test_quality_evaluation.py",
            "tests/test_retrieval_metrics.py",
        ],
        "src/doc_grounded_rag/pipeline/answer": [
            "tests/test_answer_pipeline.py",
            "tests/test_quality_evaluation.py",
        ],
        "src/doc_grounded_rag/index/": ["tests/test_embed_index_pipeline.py"],
        "src/doc_grounded_rag/config.py": [
            "tests/test_config.py",
            "tests/test_operations.py",
        ],
    }
    tests: set[str] = set()
    for path in paths:
        if (
            path.startswith("tests/test_")
            and path.endswith(".py")
            and (ROOT / path).is_file()
        ):
            tests.add(path)
            continue
        matches = next((v for k, v in groups.items() if path.startswith(k)), None)
        if matches:
            tests.update(matches)
        elif path.startswith(
            ("src/", "scripts/", "tests/", "configs/", ".github/")
        ) or path in ("uv.lock", "pyproject.toml", ".python-version"):
            tests.clear()
            break
    run_module("pytest", "-q", *sorted(tests))


def smoke() -> None:
    (ROOT / "data" / "smoke").mkdir(parents=True, exist_ok=True)
    run_module(
        "doc_grounded_rag.pipeline.ingest",
        "--input",
        "tests/fixtures/pdfs/sample_policy.pdf",
        "--output",
        "data/smoke/chunks.jsonl",
        "--mode",
        "overwrite",
    )
    index_args = (
        "--chunks",
        "data/smoke/chunks.jsonl",
        "--index",
        "data/smoke/vector.sqlite",
        "--collection",
        "dev_smoke",
    )
    # Production indexing uses cached SentenceTransformer weights on dev.
    # Inject the deterministic provider only into this plumbing smoke test.
    driver = (
        "from doc_grounded_rag.embed import HashEmbeddingProvider; "
        "from doc_grounded_rag.pipeline.embed_index_pipeline import main; "
        "raise SystemExit(main(provider=HashEmbeddingProvider()))"
    )
    run_python("-c", driver, *index_args)
    second = run_python("-c", driver, *index_args, capture=True)
    print(second.stdout, end="")
    print(second.stderr, end="", file=sys.stderr)
    summary = json.loads(second.stdout.strip().splitlines()[-1])
    if not summary["succeeded"] or summary["sync"]["written"] != 0:
        raise RuntimeError("Second indexing pass must succeed with zero writes")
    retrieval_driver = (
        "from doc_grounded_rag.embed import HashEmbeddingProvider; "
        "from doc_grounded_rag.rerank import NoOpReranker; "
        "from doc_grounded_rag.pipeline.retrieve_rerank_pipeline import main; "
        "raise SystemExit(main(provider_factory=HashEmbeddingProvider, "
        "reranker=NoOpReranker()))"
    )
    retrieval = run_python(
        "-c",
        retrieval_driver,
        "--index",
        "data/smoke/vector.sqlite",
        "--collection",
        "dev_smoke",
        "--query",
        "What is the policy?",
        "--query-id",
        "dev-smoke",
        capture=True,
    )
    print(retrieval.stdout, end="")
    print(retrieval.stderr, end="", file=sys.stderr)
    evidence = json.loads(retrieval.stdout)
    if not evidence["succeeded"] or not evidence["candidates"]:
        raise RuntimeError("Retrieval smoke must return evidence from the sample index")


def models() -> None:
    """Opt in to real cached-model tests without OS-specific shell syntax."""
    subprocess.run(
        [sys.executable, "-m", "pytest", "tests/integration", "-q"],
        cwd=ROOT,
        check=True,
        env={
            **os.environ,
            "RUN_LOCAL_MODEL_TESTS": "1",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
        },
    )


def lab_build(*, release: bool = False) -> None:
    """Install the locked frontend dependencies and build local static assets."""
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if npm is None:
        raise RuntimeError("Install Node.js 24 (see .node-version), including npm")
    commands: list[tuple[str, ...]] = [("ci", "--no-audit", "--no-fund")]
    if release:
        commands.append(("run", "format:check"))
    commands.append(("run", "build"))
    if release:
        commands.append(("test",))
    for args in commands:
        subprocess.run([npm, *args], cwd=ROOT / "lab", check=True)


def lab_index() -> None:
    """Index the lab fixture using cached real weights; repeated runs are safe."""
    run_module(
        "doc_grounded_rag.pipeline.embed_index_pipeline",
        "--chunks",
        "tests/fixtures/evaluation/benefits_v1/chunks.jsonl",
        "--index",
        "data/eval/benefits.sqlite",
        "--collection",
        "benefits-v1",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "task",
        choices=(
            "setup",
            "check",
            "noop",
            "smoke",
            "models",
            "lab-build",
            "lab-index",
            "lab",
            "release",
            "feedback",
            "health",
            "demo",
        ),
    )
    args, extra = parser.parse_known_args()
    task = args.task
    if extra and task not in {"lab", "feedback", "health", "demo"}:
        parser.error("Unexpected task arguments")
    try:
        if task == "setup":
            setup()
        elif task == "release":
            check()
            lab_build(release=True)
        elif task == "feedback":
            feedback(extra[0] if len(extra) == 1 else "")
        elif task in {"health", "demo"}:
            run_module("doc_grounded_rag.ops", task, *extra)
        elif task == "check":
            check()
        elif task == "noop":
            run_module("doc_grounded_rag.pipeline.orchestrator")
        elif task == "models":
            models()
        elif task == "lab-build":
            lab_build()
        elif task == "lab-index":
            lab_index()
        elif task == "lab":
            run_module("doc_grounded_rag.lab.server", *extra)
        else:
            smoke()
    except subprocess.CalledProcessError as exc:
        if exc.stdout:
            print(exc.stdout, end="")
        if exc.stderr:
            print(exc.stderr, end="", file=sys.stderr)
        return exc.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
