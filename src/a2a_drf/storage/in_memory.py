"""In-memory storage backend for A2A-DRF (development/testing only)."""

from typing import Any, Dict, List, Optional
from datetime import datetime
import asyncio

from a2a.types import Task, TaskStatus, Artifact
from a2a_drf.storage.base import TaskStorage, EventStorage


class InMemoryTaskStorage(TaskStorage):
    """In-memory task storage for development and testing.

    Note: This storage is not suitable for production as it:
    - Loses all data on restart
    - Only works within a single process
    - Has no persistence
    """

    def __init__(self):
        self._tasks: Dict[str, Task] = {}
        self._lock = asyncio.Lock()

    async def save_task(self, task: Task) -> None:
        """Save or update task."""
        async with self._lock:
            self._tasks[task.id] = task

    async def get_task(self, task_id: str) -> Optional[Task]:
        """Get task by ID."""
        async with self._lock:
            return self._tasks.get(task_id)

    async def update_task_status(self, task_id: str, status: TaskStatus) -> None:
        """Update task status."""
        async with self._lock:
            if task_id not in self._tasks:
                raise LookupError(f"Task {task_id} not found")

            task = self._tasks[task_id]
            task.status = status

    async def add_artifact(self, task_id: str, artifact: Artifact) -> None:
        """Add artifact to task."""
        async with self._lock:
            if task_id not in self._tasks:
                raise LookupError(f"Task {task_id} not found")

            task = self._tasks[task_id]
            artifacts = list(task.artifacts) if task.artifacts else []
            artifacts.append(artifact)
            task.artifacts = artifacts

    async def list_tasks(
        self, context_id: Optional[str] = None, limit: int = 100, offset: int = 0
    ) -> List[Task]:
        """List tasks, optionally filtered by context."""
        async with self._lock:
            tasks = list(self._tasks.values())

            if context_id:
                tasks = [t for t in tasks if t.context_id == context_id]

            return tasks[offset : offset + limit]

    async def delete_task(self, task_id: str) -> bool:
        """Delete task."""
        async with self._lock:
            if task_id in self._tasks:
                del self._tasks[task_id]
                return True
            return False

    def clear(self):
        """Clear all tasks (useful for testing)."""
        self._tasks.clear()


class InMemoryEventStorage(EventStorage):
    """In-memory event storage for development and testing.

    Note: This storage is not suitable for production.
    """

    def __init__(self):
        self._events: Dict[str, List[Dict[str, Any]]] = {}
        self._event_ids: Dict[str, int] = {}
        self._lock = asyncio.Lock()

    def _get_next_event_id(self, task_id: str) -> str:
        """Get the next sequential event ID for a task."""
        current = self._event_ids.get(task_id, 0) + 1
        self._event_ids[task_id] = current
        return str(current)

    async def save_event(self, task_id: str, event: Any) -> str:
        """Save an event."""
        async with self._lock:
            if hasattr(event, "model_dump"):
                event_data = event.model_dump(by_alias=True)
            else:
                event_data = dict(event)

            event_id = self._get_next_event_id(task_id)

            if task_id not in self._events:
                self._events[task_id] = []

            self._events[task_id].append(
                {
                    **event_data,
                    "_event_id": event_id,
                    "_timestamp": datetime.utcnow().isoformat(),
                }
            )

            return event_id

    async def get_events_for_task(self, task_id: str, limit: int = 1000) -> List[Dict[str, Any]]:
        """Get all events for a task."""
        async with self._lock:
            events = self._events.get(task_id, [])
            return list(events[:limit])

    async def get_events_since(self, task_id: str, after_event_id: str, limit: int = 1000):
        """Get all events after a specific event ID."""
        async with self._lock:
            events = self._events.get(task_id, [])
            after_event_num = self._parse_event_number(after_event_id)

            for event in events:
                if self._parse_event_number(event.get("_event_id", "0")) > after_event_num:
                    yield event

    async def delete_events_for_task(self, task_id: str) -> int:
        """Delete all events for a task."""
        async with self._lock:
            if task_id in self._events:
                count = len(self._events[task_id])
                del self._events[task_id]
                return count
            return 0

    async def cleanup_old_events(self, max_age_hours: int = 24) -> int:
        """Delete events older than specified hours."""
        # For in-memory storage, just clear all events older than now - max_age
        # This is a simplified implementation
        async with self._lock:
            total_deleted = 0

            for task_id in list(self._events.keys()):
                # For testing, we just delete all events.
                deleted = len(self._events[task_id])
                del self._events[task_id]
                total_deleted += deleted

            return total_deleted

    def clear(self):
        """Clear all events (useful for testing)."""
        self._events.clear()
        self._event_ids.clear()

    @staticmethod
    def _parse_event_number(value: Any) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0


# Convenience alias for common usage
InMemoryStorage = InMemoryTaskStorage
