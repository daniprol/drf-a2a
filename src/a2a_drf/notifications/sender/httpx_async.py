"""Async push notification sender using httpx."""

from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import Iterable
from urllib.parse import urlsplit

from a2a.types import PushNotificationConfig, Task

from a2a_drf.notifications.sender.base import PushNotificationSender
from a2a_drf.notifications.store.base import PushNotificationConfigStore

try:
    import httpx

    HTTPX_AVAILABLE = True
except ImportError:  # pragma: no cover - optional dependency
    HTTPX_AVAILABLE = False
    httpx = None  # type: ignore


logger = logging.getLogger(__name__)


class HTTPXPushNotificationSender(PushNotificationSender):
    """Send task callbacks directly with an async httpx client."""

    def __init__(
        self,
        config_store: PushNotificationConfigStore,
        client: httpx.AsyncClient | None = None,
        timeout_seconds: float = 10.0,
        max_retries: int = 3,
        retry_backoff_seconds: float = 0.5,
        retry_jitter_seconds: float = 0.2,
        retry_status_codes: Iterable[int] | None = None,
    ) -> None:
        if not HTTPX_AVAILABLE:
            raise ImportError(
                "httpx is required for HTTPXPushNotificationSender. "
                "Install with: pip install httpx"
            )

        self._config_store = config_store
        self._timeout_seconds = timeout_seconds
        self._max_retries = max(0, int(max_retries))
        self._retry_backoff_seconds = max(0.0, float(retry_backoff_seconds))
        self._retry_jitter_seconds = max(0.0, float(retry_jitter_seconds))
        self._retry_status_codes = set(retry_status_codes or {408, 425, 429, 500, 502, 503, 504})

        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(timeout=timeout_seconds)

    async def send_notification(self, task: Task) -> None:
        """Fan out callbacks for all configs linked to the task."""
        configs = await self._config_store.get_info(task.id)
        if not configs:
            return

        payload = task.model_dump(mode="json", by_alias=True, exclude_none=True)
        await asyncio.gather(
            *[self._dispatch_notification(task.id, payload, config) for config in configs],
            return_exceptions=False,
        )

    async def close(self) -> None:
        """Close owned httpx client resources."""
        if self._owns_client:
            await self._client.aclose()

    async def _dispatch_notification(
        self,
        task_id: str,
        payload: dict,
        config: PushNotificationConfig,
    ) -> bool:
        headers = {}
        if config.token:
            headers["X-A2A-Notification-Token"] = config.token

        url = config.url
        endpoint = self._endpoint_label(url)

        for attempt in range(self._max_retries + 1):
            try:
                response = await self._client.post(url, json=payload, headers=headers)
                if response.status_code < 400:
                    return True

                if response.status_code in self._retry_status_codes and attempt < self._max_retries:
                    await self._sleep_before_retry(attempt)
                    continue

                logger.warning(
                    "Push notification request failed for task %s to %s with status %s",
                    task_id,
                    endpoint,
                    response.status_code,
                )
                return False
            except Exception:  # pragma: no cover - covered by retry path behavior tests
                if attempt < self._max_retries:
                    await self._sleep_before_retry(attempt)
                    continue

                logger.exception(
                    "Push notification dispatch failed for task %s to %s",
                    task_id,
                    endpoint,
                )
                return False

        return False

    async def _sleep_before_retry(self, attempt: int) -> None:
        base = self._retry_backoff_seconds * (2**attempt)
        jitter = random.random() * self._retry_jitter_seconds
        await asyncio.sleep(base + jitter)

    @staticmethod
    def _endpoint_label(url: str) -> str:
        parsed = urlsplit(url)
        if not parsed.scheme or not parsed.netloc:
            return "[invalid-url]"
        return f"{parsed.scheme}://{parsed.netloc}{parsed.path or '/'}"
