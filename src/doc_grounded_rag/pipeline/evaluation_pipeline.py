"""Run and compare pinned retrieval and grounded-answer evaluations."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Any, Literal

from doc_grounded_rag.config import Settings
from doc_grounded_rag.contracts import RetrievalResult
from doc_grounded_rag.contracts.retrieval import RetrievalMode
from doc_grounded_rag.eval.answer_metrics import rejected_claim_counts, score_answer
from doc_grounded_rag.eval.dataset import (
    DatasetPin,
    EvaluationDataset,
    canonical_sha256,
    load_dataset,
    read_json,
)
from doc_grounded_rag.eval.quality_report import (
    Baseline,
    Case,
    QualityReport,
    compare,
    diagnose,
    summarize,
)
from doc_grounded_rag.eval.retrieval_runner import QueryEvaluation
from doc_grounded_rag.health import readiness, require_ready
from doc_grounded_rag.logging import current_run_id, run_scope
from doc_grounded_rag.pipeline.answer_service import AnswerReport, answer_retrieval
from doc_grounded_rag.pipeline.evaluate_retrieval import run_comparison


def write_json(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
        encoding="utf-8",
    )


REPLAY_SEED = 42


@run_scope()
def evaluate(
    dataset: EvaluationDataset,
    pin: DatasetPin,
    settings: Settings,
    *,
    split: Literal["dev", "test"],
    mode: RetrievalMode,
    k: int,
    runs: Path,
    model_identity: dict[str, str],
    generate: Callable[[RetrievalResult, Settings], AnswerReport] | None = None,
    modes: Sequence[RetrievalMode] = tuple(RetrievalMode),
) -> Path:
    started = perf_counter()
    pin.verify(dataset.manifest)
    if mode not in modes:
        raise ValueError("The answer mode must be evaluated")
    records: list[QueryEvaluation] = []
    retrieval = run_comparison(
        dataset, settings, split=split, k=k, modes=modes, on_evaluated=records.append
    )
    hybrid = {
        r.query.query_id: {c.chunk.chunk_id for c in r.result.candidates[:k]}
        for r in records
        if r.mode == RetrievalMode.HYBRID and r.result and not r.error
    }
    chunks = {c.chunk_id: c for c in dataset.chunks}
    cases = []
    raw = []
    for record in records:
        if record.mode != mode:
            continue
        q = record.query
        texts: list[str] = []
        if record.error or record.result is None:
            failure = record.error or {
                "stage": "retrieval",
                "message": "Missing retrieval result",
            }
            answer = AnswerReport.failure(
                q.query_id,
                q.query,
                settings.generation_model,
                failure["stage"],
                ValueError(failure["message"]),
            )
        elif generate is None:
            answer = answer_retrieval(
                record.result, settings, on_reply=texts.append, replay_seed=REPLAY_SEED
            )
        else:
            answer = generate(record.result, settings)
        raw.append(
            {
                "query_id": q.query_id,
                "raw_replies": texts,
                "generation": answer.to_dict(),
            }
        )
        scores = score_answer(
            q,
            answer.answer,
            answer.context,
            chunks,
            clarification_requested=answer.reason == "clarification_needed",
        )
        hits = (
            {c.chunk.chunk_id for c in record.result.candidates[:k]}
            if record.result
            else set()
        )
        # Diagnosis sees every passage sent to generation; ranking metrics retain k.
        retrieved = (
            {c.chunk.chunk_id for c in record.result.candidates}
            if record.result
            else set()
        )
        finding = diagnose(
            q,
            scores,
            stage=answer.error_stage,
            reason=answer.reason,
            error=answer.answer.answer_text if answer.failed else None,
            retrieved=retrieved,
            hybrid=hybrid.get(q.query_id)
            if mode == RetrievalMode.HYBRID_RERANK
            else None,
            packed_text={s.citation.chunk_id: s.text for s in answer.context.segments}
            if answer.context
            else {},
        )
        proposed = (0, 0, 0)
        if answer.faithfulness is not None:
            proposed = (
                answer.faithfulness.claim_count,
                0,
                len(answer.faithfulness.flagged_claims),
            )
        elif texts:
            proposed = rejected_claim_counts(
                texts[-1],
                {s.citation.citation_id: s.text for s in answer.context.segments}
                if answer.context
                else {},
            )
        if answer.focused_quote_used and texts:
            original = rejected_claim_counts(
                texts[0],
                {s.citation.citation_id: s.text for s in answer.context.segments}
                if answer.context
                else {},
            )
            proposed = (
                proposed[0] + original[0],
                proposed[1] + original[1],
                proposed[2] + original[2],
            )
        cases.append(
            Case(
                query_id=q.query_id,
                category=q.category,
                question=q.query,
                expected=q.expected_answer,
                observed=answer.answer.answer_text,
                scores=scores,
                retrieval=record.metrics.to_dict() if record.metrics else None,
                missed_chunks=sorted(set(q.relevant_chunk_ids) - hits),
                finding=finding,
                proposed_claims=proposed[0],
                proposed_uncited=proposed[1],
                proposed_unsupported=proposed[2],
            )
        )
    run_id = current_run_id()
    baseline = Baseline(
        schema_version="quality_baseline.v1",
        run_id=run_id,
        dataset_pin=pin,
        selected_queries_sha256=canonical_sha256(
            [q.model_dump(mode="json") for q in dataset.queries if q.split == split]
        ),
        split=split,
        mode=mode.value,
        k=k,
        metrics=summarize(cases),
        injected=generate is not None,
    )
    report = QualityReport(
        baseline=baseline,
        cases=cases,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    runs.mkdir(parents=True, exist_ok=True)
    destination = runs / run_id
    with TemporaryDirectory(dir=runs) as temp:
        # Publish a complete folder in one rename, on the same filesystem.
        folder = Path(temp) / run_id
        folder.mkdir()
        config = {
            "schema_version": "quality_config.v1",
            "run_id": run_id,
            "duration_ms": (perf_counter() - started) * 1000,
            "model": model_identity,
            "answer_mode": mode.value,
            "retrieval": retrieval["configuration"],
            "index": retrieval["index"],
            "environment": retrieval["environment"],
            "injected": baseline.injected,
            "generation_request": None
            if generate
            else {
                "temperature": 0,
                "seed": REPLAY_SEED,
                "cache_prompt": False,
                "response_format": "json_object",
                "concise_recovery": "focused_quote_and_relevance_verdict.v1",
                "style": "concise",
            },
        }
        write_json(folder / "config.json", config)
        write_json(folder / "retrieval.json", retrieval)
        write_json(folder / "answers.json", raw)
        write_json(folder / "report.json", report.model_dump(mode="json"))
        write_json(folder / "baseline.json", baseline.model_dump(mode="json"))
        (folder / "report.md").write_text(report.markdown(), encoding="utf-8")
        folder.rename(destination)
    return destination


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("--manifest", required=True, type=Path)
    run.add_argument("--dataset-pin", required=True, type=Path)
    run.add_argument("--index", required=True, type=Path)
    run.add_argument("--collection", required=True)
    run.add_argument(
        "--model-file", required=True, type=Path, help="GGUF loaded by the local server"
    )
    run.add_argument(
        "--runtime-version", required=True, help="Build of the local model server"
    )
    run.add_argument("--runs", type=Path, default=Path("eval/runs"))
    run.add_argument("--split", choices=["dev", "test"], default="dev")
    run.add_argument(
        "--answer-mode",
        choices=list(RetrievalMode),
        default=RetrievalMode.HYBRID_RERANK,
    )
    run.add_argument("--k", type=int, default=5)
    gate = commands.add_parser("compare")
    gate.add_argument("--baseline", required=True, type=Path)
    gate.add_argument("--candidate", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "compare":
            findings = compare(
                Baseline.model_validate(read_json(args.baseline)),
                Baseline.model_validate(read_json(args.candidate)),
            )
            print(json.dumps({"passed": not findings, "regressions": findings}))
            return int(bool(findings))
        dataset = load_dataset(args.manifest)
        pin = DatasetPin.model_validate(read_json(args.dataset_pin))
        pin.verify(dataset.manifest)
        settings = Settings(
            docs_dir=Path("."),
            vector_index_path=args.index,
            vector_collection_name=args.collection,
        )
        with args.model_file.open("rb") as f:
            require_ready(readiness(settings, args.runs))
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        path = evaluate(
            dataset,
            pin,
            settings,
            split=args.split,
            mode=RetrievalMode(args.answer_mode),
            k=args.k,
            runs=args.runs,
            model_identity={
                "alias": settings.generation_model,
                "gguf_sha256": digest,
                "runtime_version": args.runtime_version,
            },
        )
        report = QualityReport.model_validate_json((path / "report.json").read_bytes())
        retrieval_result: dict[str, Any] = json.loads(
            (path / "retrieval.json").read_bytes()
        )
        success = (
            bool(retrieval_result["succeeded"])
            and not report.baseline.metrics["pipeline_errors"]
        )
        print(json.dumps({"run": str(path), "run_id": path.name, "succeeded": success}))
        return int(not success)
    except (OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
