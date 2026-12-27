import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from unittest.mock import Mock

import pytest

from doc_grounded_rag.contracts.answer import Claim
from doc_grounded_rag.generate import (
    GenerationTimeout,
    GroundedPrompt,
    InvalidModelReply,
    LocalChatProvider,
    ProviderError,
    generate_reply,
)
from doc_grounded_rag.generate.local_tokenizer import token_offsets

PROMPT = GroundedPrompt(
    "rules",
    "numbered passages",
    {"type": "object"},
    (Claim(text="It is due in July.", citation_ids=("c1",)),),
)
ANSWER = '{"fact":"July","result":"answered","sentences":[1],"clarify":""}'
MISSING = '{"fact":"","result":"missing","sentences":[],"clarify":""}'


@contextmanager
def chat_server(
    responses: list[tuple[int, bytes]],
) -> Iterator[tuple[LocalChatProvider, list[tuple[str, bytes]]]]:
    requests: list[tuple[str, bytes]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            status, body = responses[len(requests)]
            size = int(self.headers["Content-Length"])
            requests.append((self.path, self.rfile.read(size)))
            self.send_response(status)
            self.end_headers()
            self.wfile.write(body)

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            yield LocalChatProvider("test-model", server.server_port), requests
        finally:
            server.shutdown()
            thread.join()


def envelope(text: str, reason: str = "stop") -> bytes:
    choice = {"message": {"content": text}, "finish_reason": reason}
    return json.dumps({"choices": [choice]}).encode()


def test_local_chat_retries_busy_server_and_parses_the_reply() -> None:
    with chat_server([(503, b""), (200, envelope(ANSWER))]) as (provider, requests):
        reply = generate_reply(PROMPT, provider)
    assert reply.sentences == (1,)
    assert len(requests) == 2 and requests[0] == requests[1]
    path, body = requests[0]
    assert path == "/v1/chat/completions"
    assert json.loads(body) == {
        "model": "test-model",
        "messages": [
            {"role": "system", "content": PROMPT.system},
            {"role": "user", "content": PROMPT.user},
        ],
        "temperature": 0,
        "stream": False,
        "max_tokens": 512,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "reply", "schema": PROMPT.response_schema},
        },
    }


def test_evaluation_replay_records_text_and_uses_fixed_uncached_request() -> None:
    received: list[str] = []
    with chat_server([(200, envelope(ANSWER))]) as (provider, requests):
        generate_reply(
            PROMPT, replace(provider, replay_seed=42, on_reply=received.append)
        )
    body = json.loads(requests[0][1])
    assert body["cache_prompt"] is False and body["seed"] == 42
    assert received == [ANSWER]


@pytest.mark.parametrize(
    "status,body,error,detail",
    [
        (400, b"", ProviderError, "HTTP 400"),
        (307, b"", ProviderError, "HTTP 307"),
        (200, b"{}", ProviderError, "one chat choice"),
        (200, envelope(ANSWER, "length"), InvalidModelReply, "output budget"),
        (200, envelope("bad"), InvalidModelReply, "JSON"),
        (200, envelope(ANSWER.replace("[1]", "[9]")), InvalidModelReply, "9"),
    ],
)
def test_permanent_failures_stop_after_one_request(
    status: int, body: bytes, error: type[Exception], detail: str
) -> None:
    with chat_server([(status, body)]) as (provider, requests):
        with pytest.raises(error, match=detail):
            generate_reply(PROMPT, provider)
        assert len(requests) == 1


@pytest.mark.parametrize(
    "cause,error,attempts",
    [
        (TimeoutError(), GenerationTimeout, 3),
        (ConnectionError(), ProviderError, 3),
        (RuntimeError(), ProviderError, 1),
    ],
)
def test_exhausted_provider_failures(
    cause: Exception, error: type[Exception], attempts: int
) -> None:
    provider = Mock()
    provider.complete.side_effect = cause
    with pytest.raises(error) as caught:
        generate_reply(PROMPT, provider, max_attempts=3, timeout_seconds=0.25)
    assert caught.value.__cause__ is cause
    assert provider.complete.call_count == attempts
    provider.complete.assert_called_with(PROMPT, timeout_seconds=0.25)


def test_timeout_can_recover_to_a_valid_abstention() -> None:
    provider = Mock()
    provider.complete.side_effect = [TimeoutError(), MISSING]
    assert generate_reply(PROMPT, provider).result == "missing"


def test_model_token_boundaries_preserve_split_utf8_characters() -> None:
    pieces = [{"piece": "A"}, {"piece": [0xC3]}, {"piece": [0xA9]}, {"piece": "!"}]
    with chat_server([(200, json.dumps({"tokens": pieces}).encode())]) as (
        provider,
        requests,
    ):
        assert token_offsets("Aé!", provider.port) == [(0, 1), (1, 1), (1, 2), (2, 3)]
        assert requests[0][0] == "/tokenize"


def test_mismatched_model_tokenization_is_actionable() -> None:
    with chat_server([(200, b'{"tokens":[{"piece":"wrong"}]}')]) as (provider, _):
        with pytest.raises(ProviderError, match="differ from source"):
            token_offsets("source", provider.port)


@pytest.mark.parametrize("timeout,attempts", [(0, 1), (float("nan"), 1), (1, 0)])
def test_invalid_policy_fails_before_provider_call(
    timeout: float, attempts: int
) -> None:
    provider = Mock()
    with pytest.raises(ValueError):
        generate_reply(PROMPT, provider, timeout_seconds=timeout, max_attempts=attempts)
    provider.complete.assert_not_called()
