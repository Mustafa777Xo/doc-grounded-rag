"""Local chat transport and validation of a single grounded completion."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
from math import isfinite
from typing import Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from doc_grounded_rag.contracts.generation import ModelReply
from doc_grounded_rag.generate.prompt_builder import GroundedPrompt
from doc_grounded_rag.logging import RagError

_Reply = TypeVar("_Reply", bound=BaseModel)


class GenerationError(RagError):
    """A failure calling the model or reading its reply."""


class GenerationTimeout(GenerationError):
    pass


class ProviderError(GenerationError):
    pass


class InvalidModelReply(GenerationError):
    pass


class CompletionProvider(Protocol):
    def complete(self, prompt: GroundedPrompt, *, timeout_seconds: float) -> str:
        """Return raw reply text. Signal transient failures with TimeoutError
        or ConnectionError. Enforce the supplied timeout in the transport.
        """
        ...


class _Message(BaseModel):
    content: str


class _Choice(BaseModel):
    message: _Message
    finish_reason: str


class _ChatResponse(BaseModel):
    choices: tuple[_Choice]
    usage: _Usage | None = None


class _Usage(BaseModel):
    prompt_tokens: int
    completion_tokens: int


@dataclass(frozen=True)
class LocalChatProvider:
    """Non-streaming chat completions from a server bound to IPv4 loopback."""

    model: str
    port: int = 8080
    max_tokens: int = 512
    on_usage: Callable[[int, int], None] | None = None
    on_reply: Callable[[str], None] | None = None
    replay_seed: int | None = None
    timeout_seconds: float = 60

    def __post_init__(self) -> None:
        if not self.model.strip() or not 1 <= self.port <= 65535 or self.max_tokens < 1:
            raise ValueError(
                "Supply a model name, valid TCP port and positive max_tokens"
            )

    def complete(self, prompt: GroundedPrompt, *, timeout_seconds: float) -> str:
        payload = json.dumps(
            {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": prompt.system},
                    {"role": "user", "content": prompt.user},
                ],
                "stream": False,
                "temperature": 0,
                "max_tokens": self.max_tokens,
                **(
                    {"seed": self.replay_seed, "cache_prompt": False}
                    if self.replay_seed is not None
                    else {}
                ),
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "reply",
                        "schema": prompt.response_schema,
                    },
                },
            }
        )
        connection = HTTPConnection(
            "127.0.0.1", self.port, timeout=min(timeout_seconds, self.timeout_seconds)
        )
        try:
            connection.request(
                "POST",
                "/v1/chat/completions",
                payload,
                headers={"Content-Type": "application/json"},
            )
            response = connection.getresponse()
            if response.status in (408, 504):
                raise TimeoutError(f"Local provider returned HTTP {response.status}")
            if response.status in (429, 502, 503):
                raise ConnectionError(f"Local provider returned HTTP {response.status}")
            if response.status != 200:
                raise ProviderError(
                    f"Local chat returned HTTP {response.status}. "
                    "Check the configured model and server logs."
                )
            body = response.read()
        except (TimeoutError, ConnectionError):
            raise
        except (HTTPException, OSError) as exc:
            raise ProviderError(
                "Failed to read a complete local HTTP response."
            ) from exc
        finally:
            connection.close()

        try:
            chat = _ChatResponse.model_validate_json(body)
            choice = chat.choices[0]
            if chat.usage is not None and self.on_usage is not None:
                self.on_usage(chat.usage.prompt_tokens, chat.usage.completion_tokens)
        except ValidationError as exc:
            raise ProviderError(
                "Expected one chat choice with message.content and finish_reason."
            ) from exc
        if self.on_reply is not None:
            self.on_reply(choice.message.content)
        if choice.finish_reason != "stop":
            raise InvalidModelReply(
                f"Chat finished with {choice.finish_reason!r}. "
                "Check the output budget and server configuration."
            )
        return choice.message.content


def request_completion(
    prompt: GroundedPrompt,
    provider: CompletionProvider,
    *,
    timeout_seconds: float | None = None,
    max_attempts: int = 2,
) -> str:
    """Request one completion with bounded transport retries."""
    if timeout_seconds is None:
        timeout_seconds = (
            provider.timeout_seconds if isinstance(provider, LocalChatProvider) else 60
        )
    if not isfinite(timeout_seconds) or timeout_seconds <= 0 or max_attempts < 1:
        raise ValueError("Use a finite positive timeout and at least one attempt.")
    for attempt in range(1, max_attempts + 1):
        try:
            return provider.complete(prompt, timeout_seconds=timeout_seconds)
        except TimeoutError as exc:
            if attempt == max_attempts:
                raise GenerationTimeout(
                    f"Completion timed out after {attempt} attempt(s). "
                    "Check model latency or increase timeout_seconds."
                ) from exc
        except ConnectionError as exc:
            if attempt == max_attempts:
                raise ProviderError(
                    f"Provider unavailable after {attempt} attempt(s). "
                    "Check that the local model server is ready."
                ) from exc
        except GenerationError:
            raise
        except Exception as exc:
            raise ProviderError("Completion failed. Check the model provider.") from exc
        time.sleep(min(0.1 * 2 ** min(attempt - 1, 4), timeout_seconds))
    raise AssertionError("At least one completion attempt is required")


def request_model(
    prompt: GroundedPrompt, provider: CompletionProvider, reply_type: type[_Reply]
) -> _Reply:
    """Request one completion and validate it as a typed follow-up reply."""
    try:
        return reply_type.model_validate_json(request_completion(prompt, provider))
    except ValidationError as exc:
        name = reply_type.__name__.strip("_")
        raise InvalidModelReply(f"Invalid {name} from the model") from exc


def generate_reply(
    prompt: GroundedPrompt,
    provider: CompletionProvider,
    *,
    timeout_seconds: float | None = None,
    max_attempts: int = 2,
) -> ModelReply:
    """Validate the provider's completion against this prompt's numbered sentences."""
    raw = request_completion(
        prompt, provider, timeout_seconds=timeout_seconds, max_attempts=max_attempts
    )

    try:
        return prompt.validate_reply(raw)
    except ValidationError as exc:
        error = exc.errors(include_input=False, include_url=False)[0]
        field = ".".join(map(str, error["loc"])) or "reply"
        raise InvalidModelReply(f"Invalid {field}: {error['msg']}") from exc
    except ValueError as exc:
        raise InvalidModelReply(str(exc)) from exc
