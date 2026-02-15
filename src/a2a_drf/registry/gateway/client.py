"""HTTP client helpers for forwarding calls to external A2A agents."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import httpx


class ExternalA2AClient:
    """Thin wrapper around httpx for A2A gateway forwarding."""

    def __init__(self, timeout_seconds: float = 30.0):
        self.timeout_seconds = timeout_seconds

    async def post_jsonrpc(self, url: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post(url, json=payload)
            try:
                body = response.json()
            except Exception:
                body = {"detail": response.text}
            return response.status_code, body

    @contextmanager
    def stream(self, url: str) -> Iterator[httpx.Response]:
        with (
            httpx.Client(timeout=self.timeout_seconds) as client,
            client.stream("GET", url) as response,
        ):
            response.raise_for_status()
            yield response
