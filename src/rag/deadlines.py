"""Bound waits on local read-only model and retrieval operations."""

from collections.abc import Callable
from concurrent.futures import Future
from contextvars import copy_context
from threading import BoundedSemaphore, Thread
from time import monotonic
from typing import TypeVar

T = TypeVar("T")
# A timed-out native operation keeps its lane until it returns. New queries
# cannot pile up additional inference threads behind a stalled local model.
_lanes = {
    stage: BoundedSemaphore(1)
    for stage in ("embedding", "dense", "index", "keyword", "reranking")
}


def bounded(stage: str, seconds: float, operation: Callable[[], T]) -> T:
    end = monotonic() + seconds
    lane = _lanes[stage]
    if not lane.acquire(timeout=seconds):
        raise TimeoutError(f"{stage} busy beyond its {seconds:g}s budget")
    result: Future[T] = Future()
    context = copy_context()

    def work() -> None:
        try:
            result.set_result(context.run(operation))
        except BaseException as exc:
            result.set_exception(exc)
        finally:
            lane.release()

    try:
        Thread(target=work, name=f"rag-{stage}", daemon=True).start()
    except RuntimeError:
        lane.release()
        raise
    try:
        return result.result(timeout=max(0, end - monotonic()))
    except TimeoutError as exc:
        if result.done():
            raise
        raise TimeoutError(f"{stage} exceeded its {seconds:g}s budget") from exc
