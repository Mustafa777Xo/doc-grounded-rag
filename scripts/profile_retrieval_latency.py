"""Trace one development comparison in a fresh process using the real offline models."""

from __future__ import annotations

import argparse
import json
import logging
import os
import time
from collections.abc import Callable
from contextlib import ExitStack
from pathlib import Path
from typing import Any
from unittest.mock import patch

from doc_grounded_rag.config import Settings
from doc_grounded_rag.embed import sentence_transformer
from doc_grounded_rag.eval.dataset import load_dataset
from doc_grounded_rag.pipeline.evaluate_retrieval import run_comparison
from doc_grounded_rag.rerank import cross_encoder


class StageTrace(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.current: dict[str, Any] = {}
        self.stages: list[dict[str, Any]] = []

    def emit(self, record: logging.LogRecord) -> None:
        event = getattr(record, "event", "")
        if event == "stage_start":
            self.current = {
                "query_id": record.__dict__["query_id"],
                "stage": record.__dict__["stage"],
            }
        elif event == "stage_finish":
            self.stages.append(
                {**self.current, "elapsed_ms": record.__dict__["duration_ms"]}
            )
            self.current = {}

    def timed_loader(self, load: Callable[..., Any]) -> Callable[..., Any]:
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            start = time.perf_counter()
            model = load(*args, **kwargs)
            self.current["model_load_ms"] = (time.perf_counter() - start) * 1000
            return model

        return wrapped


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--collection", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose an unused output path")
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    settings = Settings(
        docs_dir=Path("."),
        vector_index_path=args.index,
        vector_collection_name=args.collection,
        reranker_fallback_on_unavailable=False,
    )
    dataset = load_dataset(args.manifest, allow_dev_only=True)
    trace = StageTrace()
    logger = logging.Logger("latency", logging.INFO)
    logger.addHandler(trace)
    with ExitStack() as stack:
        for module in (sentence_transformer, cross_encoder):
            stack.enter_context(
                patch.object(
                    module, "_load_model", trace.timed_loader(module._load_model)
                )
            )
        report = run_comparison(
            dataset, settings, split="dev", k=settings.final_result_count, logger=logger
        )
    import torch

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(
            {
                "comparison": report,
                "stages": trace.stages,
                "torch_intraop_threads": torch.get_num_threads(),
                "torch_interop_threads": torch.get_num_interop_threads(),
            },
            handle,
            allow_nan=False,
        )
    if not report["succeeded"]:
        raise SystemExit("Retrieval failed; inspect the saved report")


if __name__ == "__main__":
    main()
