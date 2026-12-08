"""Declare a reference host and compare the two Sprint 3 profiles on development."""

from __future__ import annotations

import argparse
import json
import logging
import math
import multiprocessing
import os
import platform
import subprocess
from dataclasses import asdict
from importlib import import_module
from pathlib import Path
from typing import Any

import psutil
from tune_retrieval import calibrated_latency_budget, measurement, write_json

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts.retrieval import RetrievalMode
from doc_grounded_rag.eval.dataset import canonical_sha256, load_dataset
from doc_grounded_rag.eval.tuning import TuningMeasurement, quality_gates
from doc_grounded_rag.pipeline.evaluate_retrieval import run_comparison

ROOT = Path(__file__).resolve().parents[1]
BASE = Path("data/eval/fmla-v2")
MANIFEST = Path("docs/benchmarks/fmla-expanded-dev/expanded-manifest.json")
PROFILE = Path("configs/retrieval/fmla-full-union.env")


def hardware() -> dict[str, object]:
    system = platform.system()
    if system == "Windows":
        winreg = import_module("winreg")

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        ) as cpu_key:
            processor = winreg.QueryValueEx(cpu_key, "ProcessorNameString")[0]
    elif system == "Darwin":
        processor = subprocess.check_output(
            ["sysctl", "-n", "machdep.cpu.brand_string"], text=True
        ).strip()
    else:
        processor = platform.processor() or platform.machine()
        cpuinfo = Path("/proc/cpuinfo")
        if cpuinfo.is_file():
            for line in cpuinfo.read_text().splitlines():
                key, _, value = line.partition(":")
                if key.strip() in {"model name", "Hardware"}:
                    processor = value.strip()
                    break
    return {
        "system": system,
        "architecture": platform.machine(),
        "processor": processor.strip(),
        "logical_cpus": psutil.cpu_count(),
        "ram_gib_rounded": round(psutil.virtual_memory().total / 2**30),
    }


def trial(profile: Path | None, dest: Path, diagnostic: bool) -> None:
    os.chdir(ROOT)
    # Both arms use the same locked model defaults, irrespective of shell overrides.
    for name in (*Settings.model_fields, "omp_num_threads", "mkl_num_threads"):
        for key in list(os.environ):
            if key.casefold() == name:
                del os.environ[key]
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    dataset = load_dataset(
        MANIFEST, chunks_path=BASE / "chunks.jsonl", allow_dev_only=True
    )
    settings = Settings(  # type: ignore[call-arg]
        _env_file=profile,
        docs_dir=Path("."),
        vector_index_path=BASE / "retrieval.sqlite",
        vector_collection_name="fmla-v2",
        chunk_size=dataset.manifest.chunking["target_size"],
        chunk_overlap=dataset.manifest.chunking["overlap"],
        chunk_hard_max=dataset.manifest.chunking["hard_max_size"],
        reranker_fallback_on_unavailable=False,
    )
    logger = logging.Logger("paired-development", logging.ERROR)
    report = run_comparison(dataset, settings, split="dev", k=5, logger=logger)
    torch = import_module("torch")
    report["torch_threads"] = [torch.get_num_threads(), torch.get_num_interop_threads()]
    write_json(dest, report)
    if not report["succeeded"]:
        raise RuntimeError(f"Query failure in {dest}")
    if diagnostic:
        pool = settings.rerank_candidate_count
        candidates = run_comparison(
            dataset,
            settings.model_copy(update={"final_result_count": pool}),
            split="dev",
            k=pool,
            modes=(RetrievalMode.DENSE, RetrievalMode.KEYWORD, RetrievalMode.HYBRID),
            logger=logger,
        )
        write_json(dest.with_suffix(".candidates.json"), candidates)
        if not candidates["succeeded"] or candidates["index"] != report["index"]:
            raise RuntimeError("Candidate diagnostic failed or the index changed")


def compare(
    plan: dict[str, Any],
    out: Path,
    *,
    control_profile: Path | None = None,
    candidate_profile: Path = PROFILE,
) -> None:
    if plan["hardware"] != hardware():
        raise ValueError("This host differs from the declared hardware")
    budget = plan["latency_budget_ms"]
    if budget is not None and (not math.isfinite(budget) or budget <= 0):
        raise ValueError("Recorded budget must be positive and finite")
    profiles = {"default": control_profile, "candidate": candidate_profile}
    for profile in profiles.values():
        if profile is not None and not profile.is_file():
            raise ValueError(f"Missing profile: {profile}")
    plan = {
        **plan,
        "profiles": {
            arm: path.as_posix() if path is not None else None
            for arm, path in profiles.items()
        },
    }
    out.mkdir(parents=True, exist_ok=False)
    write_json(out / "declaration.json", plan)
    freeze = json.loads(
        (ROOT / "docs/benchmarks/fmla-union-validation/freeze.json").read_text()
    )
    trials = []
    identities = []
    signatures: dict[str, str] = {}
    diagnostics = {}
    for n, arm in enumerate(("default", "candidate", "candidate", "default"), 1):
        while (cpu := psutil.cpu_percent(interval=5)) > 15:
            pass
        dest = out / f"{n}-{arm}.json"
        print(f"Starting {n} {arm} at {cpu}% CPU", flush=True)
        profile = profiles[arm]
        child = multiprocessing.get_context("spawn").Process(
            target=trial, args=(profile.resolve() if profile else None, dest, n <= 2)
        )
        child.start()
        child.join()
        if child.exitcode != 0:
            raise RuntimeError(f"Failed {arm} trial; inspect {out}")
        r = json.loads(dest.read_text(encoding="utf-8"))
        identities.append(
            (r["dataset"], r["index"], r["environment"], r["torch_threads"])
        )
        if identities[-1] != identities[0] or r["index"] != freeze["index"]:
            raise ValueError("Trial inputs, execution environment or threads differ")
        sig = canonical_sha256(
            [
                (
                    p["query"]["query_id"],
                    p["mode"],
                    p["metrics"],
                    [c["chunk"]["chunk_id"] for c in p["result"]["candidates"]],
                )
                for p in r["per_query"]
            ]
        )
        if signatures.setdefault(arm, sig) != sig:
            raise ValueError(f"{arm} rankings or metrics changed across trials")
        if n <= 2:
            candidates = json.loads(
                dest.with_suffix(".candidates.json").read_text(encoding="utf-8")
            )
            diagnostics[arm] = asdict(measurement(r, candidates))
        summary = r["aggregates"]["hybrid_rerank"]
        p95 = summary["latency_ms"]["p95"]
        if n == 1:
            if budget is None:
                budget = calibrated_latency_budget(p95)
            write_json(
                out / "effective-plan.json", {**plan, "latency_budget_ms": budget}
            )
        print(f"{arm}: p95 {p95:.1f} ms (host budget {budget} ms)", flush=True)
        trials.append(
            {
                "arm": arm,
                "pre_start_cpu_percent": cpu,
                "p95_ms": p95,
                "first_ms": next(
                    p["latency_ms"]
                    for p in r["per_query"]
                    if p["mode"] == "hybrid_rerank"
                ),
                "metrics": summary["metrics"],
                "failures": summary["failed"],
                "report": dest.name,
                "configuration": r["configuration"],
            }
        )
    gates = quality_gates(
        TuningMeasurement(**diagnostics["candidate"]),
        TuningMeasurement(**diagnostics["default"]),
        latency_budget_ms=budget,
    )
    gates["latency_within_budget"] = all(
        t["p95_ms"] <= budget for t in trials if t["arm"] == "candidate"
    )
    write_json(
        out / "summary.json",
        {
            "host": plan,
            "effective_budget_ms": budget,
            "split": "dev",
            "dataset": r["dataset"],
            "index": r["index"],
            "environment": r["environment"],
            "torch_threads": r["torch_threads"],
            "trials": trials,
            "candidate_pool_measurements": diagnostics,
            "rank_and_metric_sha256": signatures,
            "development_gates": gates,
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    declare = sub.add_parser("declare")
    declare.add_argument("--name", required=True)
    declare.add_argument("--output", required=True, type=Path)
    declare.add_argument("--existing-budget-ms", type=float)
    run = sub.add_parser("compare")
    run.add_argument("--plan", required=True, type=Path)
    run.add_argument("--output-dir", required=True, type=Path)
    run.add_argument("--control-profile", type=Path, help="Defaults to app settings")
    run.add_argument("--candidate-profile", type=Path)
    args = parser.parse_args()
    if args.action == "declare":
        if args.existing_budget_ms is not None and (
            not math.isfinite(args.existing_budget_ms) or args.existing_budget_ms <= 0
        ):
            parser.error("Existing budget must be positive and finite")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        write_json(
            args.output,
            {
                "name": args.name,
                "hardware": hardware(),
                "latency_budget_ms": args.existing_budget_ms,
            },
        )
    else:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        saved = plan.get("profiles", {})
        control = args.control_profile
        if control is None and saved.get("default"):
            control = Path(saved["default"])
        compare(
            plan,
            args.output_dir.resolve(),
            control_profile=control,
            candidate_profile=args.candidate_profile
            or Path(saved.get("candidate", PROFILE)),
        )


if __name__ == "__main__":
    main()
