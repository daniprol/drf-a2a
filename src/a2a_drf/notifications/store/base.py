"""Push notification configuration store abstractions."""

from __future__ import annotations

from abc import ABC, abstractmethod

from a2a.types import PushNotificationConfig


class PushNotificationConfigStore(ABC):
    """Interface for storing push notification configurations by task."""

    @abstractmethod
    async def set_info(self, task_id: str, notification_config: PushNotificationConfig) -> None:
        """Set or update push notification configuration for a task."""
        raise NotImplementedError

    @abstractmethod
    async def get_info(self, task_id: str) -> list[PushNotificationConfig]:
        """List push notification configurations for a task."""
        raise NotImplementedError

    @abstractmethod
    async def delete_info(self, task_id: str, config_id: str | None = None) -> None:
        """Delete one or all push notification configurations for a task."""
        raise NotImplementedError
