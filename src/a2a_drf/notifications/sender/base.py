"""Push notification sender abstractions."""

from __future__ import annotations

from abc import ABC, abstractmethod

from a2a.types import Task


class PushNotificationSender(ABC):
    """Interface for sending webhook callbacks for task updates."""

    @abstractmethod
    async def send_notification(self, task: Task) -> None:
        """Send task update notification(s) for a task."""
        raise NotImplementedError
