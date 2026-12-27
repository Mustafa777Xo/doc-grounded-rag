from __future__ import annotations

import importlib
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, cast

import numpy as np

from doc_grounded_rag.model_cache import cached_model_path


class RerankerUnavailableError(RuntimeError):
    """The pinned local model could not be loaded."""


@dataclass(frozen=True)
class PairScore:
    score: float
    input_tokens: int

    def __post_init__(self) -> None:
        if not math.isfinite(self.score):
            raise ValueError("cross-encoder score must be finite")
        if self.input_tokens < 1:
            raise ValueError("input_tokens must be positive")


class PairScorer(Protocol):
    def score(self, pairs: Sequence[tuple[str, str]]) -> tuple[PairScore, ...]: ...


class CrossEncoderModel(Protocol):
    @property
    def tokenizer(self) -> Any: ...

    def predict(self, pairs: list[tuple[str, str]], **kwargs: object) -> Any: ...


class LocalCrossEncoderScorer:
    def __init__(
        self,
        *,
        model_name: str,
        model_revision: str,
        max_sequence_length: int,
        model_loader: Callable[..., CrossEncoderModel] | None = None,
    ) -> None:
        if not model_name or not model_revision:
            raise ValueError("model identity cannot be empty")
        if not 3 <= max_sequence_length <= 512:
            raise ValueError("max_sequence_length must be between 3 and 512")
        self.max_sequence_length = max_sequence_length
        loader = model_loader if model_loader is not None else _load_model
        try:
            self._model = loader(
                model_name,
                revision=model_revision,
                device="cpu",
                local_files_only=True,
                trust_remote_code=False,
                max_length=max_sequence_length,
                model_kwargs={"use_safetensors": False},
            )
        except Exception as exc:
            raise RerankerUnavailableError(
                f"Cannot load cached reranker {model_name!r} at {model_revision!r}. "
                "Run `dgrag-ops prefetch` "
                "before offline use."
            ) from exc

    def score(self, pairs: Sequence[tuple[str, str]]) -> tuple[PairScore, ...]:
        if not pairs:
            return ()
        # Count the same pair tokens, including special tokens, before truncation.
        # Full chunk text and offsets stay intact in the candidate contract.
        encoded = self._model.tokenizer(
            [pair[0] for pair in pairs],
            [pair[1] for pair in pairs],
            add_special_tokens=True,
            padding=False,
            truncation=False,
            return_length=True,
            verbose=False,
        )
        lengths = tuple(int(length) for length in encoded["length"])
        raw = self._model.predict(
            list(pairs),
            batch_size=len(pairs),
            show_progress_bar=False,
            convert_to_numpy=True,
            apply_softmax=False,
            processing_kwargs={
                "text": {
                    "max_length": self.max_sequence_length,
                    "truncation": "longest_first",
                    "padding": True,
                }
            },
        )
        scores = np.asarray(raw)
        if scores.ndim != 1 or len(scores) != len(pairs) or len(lengths) != len(pairs):
            raise ValueError("cross-encoder output count does not match input pairs")
        return tuple(
            PairScore(float(score), length)
            for score, length in zip(scores, lengths, strict=True)
        )


def _load_model(
    model_name: str, *, revision: str, **kwargs: object
) -> CrossEncoderModel:
    module = importlib.import_module("sentence_transformers")
    torch = importlib.import_module("torch")
    model_class = cast(Callable[..., CrossEncoderModel], module.CrossEncoder)
    # Preserve raw logits rather than a sigmoid transform of the relevance score.
    path = cached_model_path(model_name, revision)
    return model_class(path, activation_fn=torch.nn.Identity(), **kwargs)
