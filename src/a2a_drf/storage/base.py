"""Storage backends for A2A-DRF.

This module provides abstract base classes and implementations for storing
A2A tasks and events.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, AsyncIterator, Union
from datetime import datetime
import asyncio
import json

from a2a.types import Task, TaskStatus, Artifact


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
        """Update the status of a task."""
        raise NotImplementedError

    @abstractmethod
    async def add_artifact(self, task_id: str, artifact: Artifact) -> None:
        """Add an artifact to a task."""
        raise NotImplementedError

    @abstractmethod
    async def list_tasks(
        self, context_id: Optional[str] = None, limit: int = 100, offset: int = 0
    ) -> List[Task]:
        """List tasks, optionally filtered by context."""
        raise NotImplementedError

    @abstractmethod
    async def delete_task(self, task_id: str) -> bool:
        """Delete a task."""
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
        """Get all events after a specific event ID."""
        raise NotImplementedError

    @abstractmethod
    async def delete_events_for_task(self, task_id: str) -> int:
        """Delete all events for a task."""
        raise NotImplementedError


def _serialize_event(event: Any) -> Dict[str, Any]:
    """Serialize event to dict."""
    if hasattr(event, "model_dump"):
        return event.model_dump(by_alias=True)
    elif isinstance(event, dict):
        return event
    else:
        raise ValueError(f"Cannot serialize event: {type(event)}")


class InMemoryTaskStorage(TaskStorage):
    """In-memory task storage for development and testing."""

    def __init__(self):
        self._tasks: Dict[str, Task] = {}
        self._lock = asyncio.Lock()

    async def save_task(self, task: Task) -> None:
        async with self._lock:
            self._tasks[task.id] = task

    async def get_task(self, task_id: str) -> Optional[Task]:
        async with self._lock:
            return self._tasks.get(task_id)

    async def update_task_status(self, task_id: str, status: TaskStatus) -> None:
        async with self._lock:
            if task_id not in self._tasks:
                raise TaskNotFoundError(f"Task {task_id} not found")

            task = self._tasks[task_id]
            task_data = task.model_dump()
            task_data["status"] = status.model_dump()
            self._tasks[task_id] = Task.model_validate(task_data)

    async def add_artifact(self, task_id: str, artifact: Artifact) -> None:
        async with self._lock:
            if task_id not in self._tasks:
                raise TaskNotFoundError(f"Task {task_id} not found")

            task = self._tasks[task_id]
            task_data = task.model_dump()
            if "artifacts" not in task_data or task_data["artifacts"] is None:
                task_data["artifacts"] = []
            task_data["artifacts"].append(artifact.model_dump())
            self._tasks[task_id] = Task.model_validate(task_data)

    async def list_tasks(
        self, context_id: Optional[str] = None, limit: int = 100, offset: int = 0
    ) -> List[Task]:
        async with self._lock:
            tasks = list(self._tasks.values())

            if context_id:
                tasks = [t for t in tasks if t.context_id == context_id]

            tasks.sort(key=lambda t: t.created_at or datetime.min, reverse=True)
            return tasks[offset : offset + limit]

    async def delete_task(self, task_id: str) -> bool:
        async with self._lock:
            if task_id in self._tasks:
                del self._tasks[task_id]
                return True
            return False


class InMemoryEventStorage(EventStorage):
    """In-memory event storage for development and testing."""

    def __init__(self):
        self._events: Dict[str, List[Dict[str, Any]]] = {}
        self._event_counter = 0
        self._lock = asyncio.Lock()

    async def save_event(self, task_id: str, event: Any) -> str:
        async with self._lock:
            if task_id not in self._events:
                self._events[task_id] = []

            self._event_counter += 1
            event_id = str(self._event_counter)

            event_data = _serialize_event(event)
            event_data["_event_id"] = event_id
            event_data["_timestamp"] = datetime.utcnow().isoformat()

            self._events[task_id].append(event_data)
            return event_id

    async def get_events_for_task(self, task_id: str, limit: int = 1000) -> List[Dict[str, Any]]:
        async with self._lock:
            events = self._events.get(task_id, [])
            return events[-limit:]

    async def get_events_since(
        self, task_id: str, after_event_id: str, limit: int = 1000
    ) -> AsyncIterator[Dict[str, Any]]:
        events = await self.get_events_for_task(task_id, limit * 2)
        found = False

        for event in events:
            if found:
                yield event
            elif event.get("_event_id") == after_event_id:
                found = True


# Import TaskNotFoundError at module level to avoid circular imports
from a2a_drf.exceptions import TaskNotFoundError
