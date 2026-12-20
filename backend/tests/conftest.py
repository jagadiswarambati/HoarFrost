"""Shared pytest fixtures, including a no-network safety guard (RULES.md Q-6)."""

from __future__ import annotations

import socket
from collections.abc import Generator
from typing import Any

import pytest


@pytest.fixture(autouse=True)
def block_network(
    monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> Generator[None]:
    """Fail any unit test that attempts to open an outbound network socket."""
    if request.node.get_closest_marker("network") is not None:
        yield
        return

    real_connect = socket.socket.connect

    def _guarded_connect(self: socket.socket, address: Any) -> Any:
        host = address[0] if isinstance(address, tuple) and address else ""
        if host in {"127.0.0.1", "::1", "localhost"}:
            return real_connect(self, address)
        raise RuntimeError(f"Network access is forbidden in unit tests (target: {address!r})")

    monkeypatch.setattr(socket.socket, "connect", _guarded_connect)
    yield
