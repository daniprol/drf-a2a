"""Gateway service to proxy calls to registered agents."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import httpx

from a2a_drf.registry.exceptions import RegistryGatewayError
from a2a_drf.registry.gateway.client import ExternalA2AClient


class RegistryGatewayService:
    """Proxy JSON-RPC and SSE requests to registered agents."""

    def __init__(
        self,
        client: ExternalA2AClient | None = None,
        timeout_seconds: float = 30.0,
    ):
        self.client = client or ExternalA2AClient(timeout_seconds=timeout_seconds)

    async def proxy_rpc(
        self,
        rpc_url: str,
        payload: dict[str, Any],
    ) -> tuple[int, dict[str, Any]]:
        try:
            return await self.client.post_jsonrpc(rpc_url, payload)
        except httpx.HTTPError as exc:
            raise RegistryGatewayError(f"Gateway upstream request failed: {exc}") from exc

    def proxy_stream(self, stream_url: str) -> Iterator[bytes]:
        try:
            with self.client.stream(stream_url) as response:
                for chunk in response.iter_bytes():
                    if chunk:
                        yield chunk
        except httpx.HTTPError as exc:
            raise RegistryGatewayError(f"Gateway upstream stream failed: {exc}") from exc
