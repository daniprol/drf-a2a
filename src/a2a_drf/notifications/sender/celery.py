"""Celery-backed push notification sender."""

from __future__ import annotations

import logging
from typing import Any

from a2a.types import Task

from a2a_drf.notifications.sender.base import PushNotificationSender
from a2a_drf.notifications.store.base import PushNotificationConfigStore

try:
    from celery import Celery

    CELERY_AVAILABLE = True
except ImportError:  # pragma: no cover - optional dependency
    CELERY_AVAILABLE = False
    Celery = Any  # type: ignore[assignment]


logger = logging.getLogger(__name__)


class CeleryPushNotificationSender(PushNotificationSender):
    """Queue push callback delivery in Celery workers with retry semantics."""

    def __init__(
        self,
        config_store: PushNotificationConfigStore,
        celery_app: Celery,
        task_name: str = "a2a_drf.send_push_notification",
        timeout_seconds: float = 10.0,
        max_retries: int = 5,
        retry_backoff: bool = True,
        retry_jitter: bool = True,
        queue_name: str | None = None,
    ) -> None:
        if not CELERY_AVAILABLE:
            raise ImportError(
                "Celery is required for CeleryPushNotificationSender. "
                "Install with: pip install a2a-drf[celery]"
            )

        self._config_store = config_store
        self._celery = celery_app
        self._task_name = task_name
        self._timeout_seconds = timeout_seconds
        self._max_retries = max(0, int(max_retries))
        self._retry_backoff = retry_backoff
        self._retry_jitter = retry_jitter
        self._queue_name = queue_name

        self._register_task()

    def _register_task(self) -> None:
        soft_limit = max(1, int(self._timeout_seconds)) + 5
        hard_limit = max(1, int(self._timeout_seconds)) + 10

        @self._celery.task(
            bind=True,
            name=self._task_name,
            autoretry_for=(Exception,),
            retry_backoff=self._retry_backoff,
            retry_jitter=self._retry_jitter,
            retry_kwargs={"max_retries": self._max_retries},
            soft_time_limit=soft_limit,
            time_limit=hard_limit,
        )
        def _send_push_notification(
            celery_task_instance: Any,
            url: str,
            payload: dict,
            token: str | None = None,
            timeout_seconds: float = 10.0,
        ) -> dict[str, str]:
            try:
                import httpx
            except ImportError as exc:  # pragma: no cover - dependency validation
                raise RuntimeError("httpx is required in Celery workers for push delivery") from exc

            headers = {}
            if token:
                headers["X-A2A-Notification-Token"] = token

            response = httpx.post(url, json=payload, headers=headers, timeout=timeout_seconds)
            response.raise_for_status()
            return {"status": "ok"}

        self._send_push_notification = _send_push_notification

    async def send_notification(self, task: Task) -> None:
        """Enqueue one Celery job per configured callback endpoint."""
        configs = await self._config_store.get_info(task.id)
        if not configs:
            return

        payload = task.model_dump(mode="json", by_alias=True, exclude_none=True)
        for config in configs:
            kwargs = {
                "url": config.url,
                "payload": payload,
                "token": config.token,
                "timeout_seconds": self._timeout_seconds,
            }
            if self._queue_name:
                self._send_push_notification.apply_async(kwargs=kwargs, queue=self._queue_name)
            else:
                self._send_push_notification.apply_async(kwargs=kwargs)

        logger.info("Queued %s push notification job(s) for task %s", len(configs), task.id)
