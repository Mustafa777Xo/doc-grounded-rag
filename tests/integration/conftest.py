from __future__ import annotations

import socket

import pytest


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cached models must load without the Hugging Face offline flags."""

    def refuse(*args: object, **kwargs: object) -> None:
        pytest.fail("Loading a cached model tried to use the network")

    monkeypatch.setattr(socket, "getaddrinfo", refuse)
