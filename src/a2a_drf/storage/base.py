"""Storage backend abstractions for A2A tasks and events."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, AsyncIterator, Dict, List, Optional

from a2a.types import Artifact, Task, TaskStatus


class TaskStorage(ABC):
    """Abstract base class for task storage backends."""

    @abstractmethod
    async def save_task(self, task: Task) -> None:
        """Save or update a task."""
        raise NotImplementedError

    @abstractmethod
    async def get_task(self, task_id: str) -> Optional[Task]:
        """Get a task by ID."""
        raise NotImplementedError

    @abstractmethod
    async def update_task_status(self, task_id: str, status: TaskStatus) -> None:
        """Update task status."""
        raise NotImplementedError

    @abstractmethod
    async def add_artifact(self, task_id: str, artifact: Artifact) -> None:
        """Add artifact to task."""
        raise NotImplementedError

    @abstractmethod
    async def list_tasks(
        self, context_id: Optional[str] = None, limit: int = 100, offset: int = 0
    ) -> List[Task]:
        """List tasks, optionally filtered by context."""
        raise NotImplementedError

    @abstractmethod
    async def delete_task(self, task_id: str) -> bool:
        """Delete task by ID."""
        raise NotImplementedError


class EventStorage(ABC):
    """Abstract base class for event storage backends."""

    @abstractmethod
    async def save_event(self, task_id: str, event: Any) -> str:
        """Save an event and return its ID."""
        raise NotImplementedError

    @abstractmethod
    async def get_events_for_task(self, task_id: str, limit: int = 1000) -> List[Dict[str, Any]]:
        """Get all events for a task."""
        raise NotImplementedError

    @abstractmethod
    async def get_events_since(
        self, task_id: str, after_event_id: str, limit: int = 1000
    ) -> AsyncIterator[Dict[str, Any]]:
        """Get events after an event id."""
        raise NotImplementedError

    @abstractmethod
    async def delete_events_for_task(self, task_id: str) -> int:
        """Delete all events for a task."""
        raise NotImplementedError


def serialize_event(event: Any) -> Dict[str, Any]:
    """Serialize an event object to a plain dictionary."""
    if hasattr(event, "model_dump"):
        return event.model_dump(by_alias=True)
    if isinstance(event, dict):
        return event
    return dict(event)

