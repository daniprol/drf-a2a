"""In-memory push notification config store."""

from __future__ import annotations

import asyncio

from a2a.types import PushNotificationConfig

from a2a_drf.notifications.store.base import PushNotificationConfigStore


class InMemoryPushNotificationConfigStore(PushNotificationConfigStore):
    """In-memory push config storage for development/testing."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._configs: dict[str, list[PushNotificationConfig]] = {}

    async def set_info(self, task_id: str, notification_config: PushNotificationConfig) -> None:
        """Set or update push notification config for a task."""
        async with self._lock:
            config = notification_config.model_copy(deep=True)
            if not config.id:
                config.id = task_id

            if task_id not in self._configs:
                self._configs[task_id] = []

            existing = self._configs[task_id]
            for idx, item in enumerate(existing):
                if item.id == config.id:
                    existing[idx] = config
                    break
            else:
                existing.append(config)

    async def get_info(self, task_id: str) -> list[PushNotificationConfig]:
        """List push notification configs for a task."""
        async with self._lock:
            return [item.model_copy(deep=True) for item in self._configs.get(task_id, [])]

    async def delete_info(self, task_id: str, config_id: str | None = None) -> None:
        """Delete one or all configs for a task."""
        async with self._lock:
            if task_id not in self._configs:
                return

            if config_id is None:
                del self._configs[task_id]
                return

            kept = [config for config in self._configs[task_id] if config.id != config_id]
            if kept:
                self._configs[task_id] = kept
            else:
                del self._configs[task_id]
