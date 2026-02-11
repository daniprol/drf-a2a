"""Task execution backend abstractions."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any

from a2a.types import Message, Task, TaskStatus

if TYPE_CHECKING:
    from a2a_drf.queue.base import EventQueue
    from a2a_drf.storage.base import TaskStorage

logger = logging.getLogger(__name__)


class AgentExecutor(ABC):
    """Abstract base class for agent executors."""

    @abstractmethod
    async def execute(self, message: Message) -> Any:
        """Execute the agent logic for a message."""
        raise NotImplementedError

    @abstractmethod
    async def cancel(self) -> None:
        """Cancel current execution."""
        raise NotImplementedError


class TaskBackend(ABC):
    """Abstract base class for task execution backends."""

    def __init__(self, storage: TaskStorage, queue: EventQueue | None = None):
        self.storage = storage
        self.queue = queue

    @abstractmethod
    async def submit_task(self, task: Task, message: Message, executor: AgentExecutor) -> None:
        """Submit a task for execution."""
        raise NotImplementedError

    @abstractmethod
    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a running task."""
        raise NotImplementedError

    @abstractmethod
    async def get_task_status(self, task_id: str) -> TaskStatus | None:
        """Get current task status."""
        raise NotImplementedError

    async def _publish_status_event(self, task_id: str, status: TaskStatus) -> None:
        """Publish a status event if a queue backend is configured."""
        if self.queue is None:
            return

        event = {
            "type": f"task.{status.state.value}",
            "taskId": task_id,
            "status": status.model_dump(by_alias=True, mode="json"),
        }
        try:
            await self.queue.publish(task_id, event)
        except Exception:
            logger.exception("Failed to publish task status event for %s", task_id)

    async def _update_task_status(self, task_id: str, status: TaskStatus) -> None:
        """Update task status in storage and publish status event."""
        await self.storage.update_task_status(task_id, status)
        await self._publish_status_event(task_id, status)
        await self._notify_task_update(task_id)

    async def _notify_task_update(self, task_id: str) -> None:
        """Send task callback notifications if a notification service is configured."""
        notification_service = getattr(self, "notification_service", None)
        if notification_service is None:
            return

        task = await self.storage.get_task(task_id)
        if task is None:
            return

        try:
            await notification_service.send_task_notification(task)
        except Exception:
            logger.exception("Failed to send task notifications for %s", task_id)
