"""Storage backends for A2A-DRF.

This module provides abstract base classes and implementations for storing
A2A tasks, artifacts, and events.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, AsyncIterator, Union
import json
import os
import asyncio
from pathlib import Path
from datetime import datetime
from contextlib import asynccontextmanager

from a2a.types import Task, TaskStatus, Artifact


class TaskStorage(ABC):
    """Abstract base class for task storage backends.

    All task storage implementations must inherit from this class
    and implement the abstract methods.
    """

    @abstractmethod
    async def save_task(self, task: Task) -> None:
        """Save or update a task.

        Args:
            task: The task to save. If a task with the same ID exists,
                  it should be updated.
        """
        raise NotImplementedError

    @abstractmethod
    async def get_task(self, task_id: str) -> Optional[Task]:
        """Get a task by ID.

        Args:
            task_id: The unique task identifier.

        Returns:
            The task if found, None otherwise.
        """
        raise NotImplementedError

    @abstractmethod
    async def update_task_status(self, task_id: str, status: TaskStatus) -> None:
        """Update the status of a task.

        Args:
            task_id: The task to update.
            status: The new status.

        Raises:
            TaskNotFoundError: If the task doesn't exist.
        """
        raise NotImplementedError

    @abstractmethod
    async def add_artifact(self, task_id: str, artifact: Artifact) -> None:
        """Add an artifact to a task.

        Args:
            task_id: The task to add the artifact to.
            artifact: The artifact to add.

        Raises:
            TaskNotFoundError: If the task doesn't exist.
        """
        raise NotImplementedError

    @abstractmethod
    async def list_tasks(
        self, context_id: Optional[str] = None, limit: int = 100, offset: int = 0
    ) -> List[Task]:
        """List tasks, optionally filtered by context.

        Args:
            context_id: Optional context ID to filter by.
            limit: Maximum number of tasks to return.
            offset: Number of tasks to skip.

        Returns:
            List of tasks ordered by creation date (newest first).
        """
        raise NotImplementedError

    @abstractmethod
    async def delete_task(self, task_id: str) -> bool:
        """Delete a task.

        Args:
            task_id: The task to delete.

        Returns:
            True if the task was deleted, False if it didn't exist.
        """
        raise NotImplementedError


class EventStorage(ABC):
    """Abstract base class for event storage backends.

    Event storage is used to persist events for replay capability in SSE streams.
    """

    @abstractmethod
    async def save_event(self, task_id: str, event: Union[Dict[str, Any], Any]) -> str:
        """Save an event.

        Args:
            task_id: The task ID this event belongs to.
            event: The event data (dict or pydantic model).

        Returns:
            The unique event ID.
        """
        raise NotImplementedError

    @abstractmethod
    async def get_events_for_task(self, task_id: str, limit: int = 1000) -> List[Dict[str, Any]]:
        """Get all events for a task.

        Args:
            task_id: The task ID.
            limit: Maximum number of events to return.

        Returns:
            List of events ordered by creation time.
        """
        raise NotImplementedError

    @abstractmethod
    async def get_events_since(
        self, task_id: str, after_event_id: str, limit: int = 1000
    ) -> AsyncIterator[Dict[str, Any]]:
        """Get all events after a specific event ID.

        Args:
            task_id: The task ID.
            after_event_id: Return events after this ID.
            limit: Maximum number of events to return.

        Yields:
            Events ordered by creation time.
        """
        raise NotImplementedError

    @abstractmethod
    async def delete_events_for_task(self, task_id: str) -> int:
        """Delete all events for a task.

        Args:
            task_id: The task ID.

        Returns:
            Number of events deleted.
        """
        raise NotImplementedError

    @abstractmethod
    async def cleanup_old_events(self, max_age_hours: int = 24) -> int:
        """Delete events older than specified hours.

        Args:
            max_age_hours: Maximum age of events to keep.

        Returns:
            Number of events deleted.
        """
        raise NotImplementedError


class InMemoryTaskStorage(TaskStorage):
    """In-memory task storage for development and testing.

    This storage keeps all tasks in memory and is lost when the process restarts.
    Not suitable for production use.
    """

    def __init__(self):
        self._tasks: Dict[str, Task] = {}
        self._lock = asyncio.Lock()

    async def save_task(self, task: Task) -> None:
        """Save or update a task."""
        async with self._lock:
            self._tasks[task.id] = task

    async def get_task(self, task_id: str) -> Optional[Task]:
        """Get a task by ID."""
        async with self._lock:
            return self._tasks.get(task_id)

    async def update_task_status(self, task_id: str, status: TaskStatus) -> None:
        """Update the status of a task."""
        async with self._lock:
            if task_id not in self._tasks:
                from a2a_drf.exceptions import TaskNotFoundError

                raise TaskNotFoundError(f"Task {task_id} not found")

            task = self._tasks[task_id]
            # Create new task with updated status
            task_data = task.model_dump()
            task_data["status"] = status.model_dump()
            self._tasks[task_id] = Task.model_validate(task_data)

    async def add_artifact(self, task_id: str, artifact: Artifact) -> None:
        """Add an artifact to a task."""
        async with self._lock:
            if task_id not in self._tasks:
                from a2a_drf.exceptions import TaskNotFoundError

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
        """List tasks, optionally filtered by context."""
        async with self._lock:
            tasks = list(self._tasks.values())

            if context_id:
                tasks = [t for t in tasks if t.context_id == context_id]

            # Sort by creation time (newest first)
            tasks.sort(key=lambda t: t.created_at or datetime.min, reverse=True)

            return tasks[offset : offset + limit]

    async def delete_task(self, task_id: str) -> bool:
        """Delete a task."""
        async with self._lock:
            if task_id in self._tasks:
                del self._tasks[task_id]
                return True
            return False


class InMemoryEventStorage(EventStorage):
    """In-memory event storage for development and testing.

    Events are stored in memory and lost when the process restarts.
    """

    def __init__(self):
        self._events: Dict[str, List[Dict[str, Any]]] = {}
        self._event_counter = 0
        self._lock = asyncio.Lock()

    async def save_event(self, task_id: str, event: Union[Dict[str, Any], Any]) -> str:
        """Save an event."""
        async with self._lock:
            if task_id not in self._events:
                self._events[task_id] = []

            self._event_counter += 1
            event_id = str(self._event_counter)

            # Convert pydantic model to dict if needed
            if hasattr(event, "model_dump"):
                event_data = event.model_dump(by_alias=True)
            else:
                event_data = dict(event)

            event_data["_event_id"] = event_id
            event_data["_timestamp"] = datetime.utcnow().isoformat()

            self._events[task_id].append(event_data)
            return event_id

    async def get_events_for_task(self, task_id: str, limit: int = 1000) -> List[Dict[str, Any]]:
        """Get all events for a task."""
        async with self._lock:
            events = self._events.get(task_id, [])
            return events[-limit:]

    async def get_events_since(
        self, task_id: str, after_event_id: str, limit: int = 1000
    ) -> AsyncIterator[Dict[str, Any]]:
        """Get all events after a specific event ID."""
        events = await self.get_events_for_task(task_id, limit)
        found = False

        for event in events:
            if found:
                yield event
            elif event.get("_event_id") == after_event_id:
                found = True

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
        # In-memory storage doesn't persist, so nothing to clean up
        return 0


class FileBasedTaskStorage(TaskStorage):
    """File-based task storage using JSON files.

    Each task is stored as a separate JSON file in a directory structure.
    Suitable for simple deployments without database requirements.
    """

    def __init__(self, base_path: Union[str, Path]):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
        self._lock = asyncio.Lock()

    def _get_task_path(self, task_id: str) -> Path:
        """Get the file path for a task."""
        # Use first 2 chars of task ID as subdirectory for distribution
        subdir = task_id[:2] if len(task_id) >= 2 else "xx"
        task_dir = self.base_path / subdir
        task_dir.mkdir(exist_ok=True)
        return task_dir / f"{task_id}.json"

    async def save_task(self, task: Task) -> None:
        """Save or update a task."""
        task_path = self._get_task_path(task.id)
        task_data = task.model_dump(by_alias=True)

        async with self._lock:
            with open(task_path, "w") as f:
                json.dump(task_data, f, indent=2, default=str)

    async def get_task(self, task_id: str) -> Optional[Task]:
        """Get a task by ID."""
        task_path = self._get_task_path(task_id)

        if not task_path.exists():
            return None

        async with self._lock:
            with open(task_path, "r") as f:
                task_data = json.load(f)

        return Task.model_validate(task_data)

    async def update_task_status(self, task_id: str, status: TaskStatus) -> None:
        """Update the status of a task."""
        task = await self.get_task(task_id)
        if not task:
            from a2a_drf.exceptions import TaskNotFoundError

            raise TaskNotFoundError(f"Task {task_id} not found")

        task_data = task.model_dump(by_alias=True)
        task_data["status"] = status.model_dump(by_alias=True)
        updated_task = Task.model_validate(task_data)
        await self.save_task(updated_task)

    async def add_artifact(self, task_id: str, artifact: Artifact) -> None:
        """Add an artifact to a task."""
        task = await self.get_task(task_id)
        if not task:
            from a2a_drf.exceptions import TaskNotFoundError

            raise TaskNotFoundError(f"Task {task_id} not found")

        task_data = task.model_dump(by_alias=True)
        if "artifacts" not in task_data or task_data["artifacts"] is None:
            task_data["artifacts"] = []
        task_data["artifacts"].append(artifact.model_dump(by_alias=True))
        updated_task = Task.model_validate(task_data)
        await self.save_task(updated_task)

    async def list_tasks(
        self, context_id: Optional[str] = None, limit: int = 100, offset: int = 0
    ) -> List[Task]:
        """List tasks, optionally filtered by context."""
        tasks = []

        # Find all JSON files in all subdirectories
        for task_file in self.base_path.rglob("*.json"):
            try:
                with open(task_file, "r") as f:
                    task_data = json.load(f)

                if context_id and task_data.get("contextId") != context_id:
                    continue

                tasks.append(Task.model_validate(task_data))
            except (json.JSONDecodeError, Exception):
                # Skip invalid files
                continue

        # Sort by creation time (newest first)
        tasks.sort(key=lambda t: t.created_at or datetime.min, reverse=True)

        return tasks[offset : offset + limit]

    async def delete_task(self, task_id: str) -> bool:
        """Delete a task."""
        task_path = self._get_task_path(task_id)

        if task_path.exists():
            task_path.unlink()
            return True
        return False


class FileBasedEventStorage(EventStorage):
    """File-based event storage using JSON files.

    Events are stored in append-only JSON lines files per task.
    """

    def __init__(self, base_path: Union[str, Path]):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
        self._counters: Dict[str, int] = {}
        self._lock = asyncio.Lock()

    def _get_events_path(self, task_id: str) -> Path:
        """Get the file path for a task's events."""
        subdir = task_id[:2] if len(task_id) >= 2 else "xx"
        events_dir = self.base_path / subdir
        events_dir.mkdir(exist_ok=True)
        return events_dir / f"{task_id}_events.jsonl"

    async def save_event(self, task_id: str, event: Union[Dict[str, Any], Any]) -> str:
        """Save an event."""
        events_path = self._get_events_path(task_id)

        async with self._lock:
            if task_id not in self._counters:
                # Count existing events
                if events_path.exists():
                    with open(events_path, "r") as f:
                        self._counters[task_id] = sum(1 for _ in f)
                else:
                    self._counters[task_id] = 0

            self._counters[task_id] += 1
            event_id = str(self._counters[task_id])

            # Convert pydantic model to dict if needed
            if hasattr(event, "model_dump"):
                event_data = event.model_dump(by_alias=True)
            else:
                event_data = dict(event)

            event_data["_event_id"] = event_id
            event_data["_timestamp"] = datetime.utcnow().isoformat()

            with open(events_path, "a") as f:
                f.write(json.dumps(event_data, default=str) + "\n")

            return event_id

    async def get_events_for_task(self, task_id: str, limit: int = 1000) -> List[Dict[str, Any]]:
        """Get all events for a task."""
        events_path = self._get_events_path(task_id)
        events = []

        if not events_path.exists():
            return events

        with open(events_path, "r") as f:
            for line in f:
                if line.strip():
                    events.append(json.loads(line))

        return events[-limit:]

    async def get_events_since(
        self, task_id: str, after_event_id: str, limit: int = 1000
    ) -> AsyncIterator[Dict[str, Any]]:
        """Get all events after a specific event ID."""
        events = await self.get_events_for_task(task_id, limit * 2)  # Get more to filter
        found = False
        count = 0

        for event in events:
            if count >= limit:
                break

            if found:
                yield event
                count += 1
            elif event.get("_event_id") == after_event_id:
                found = True

    async def delete_events_for_task(self, task_id: str) -> int:
        """Delete all events for a task."""
        events_path = self._get_events_path(task_id)

        async with self._lock:
            if events_path.exists():
                # Count lines
                with open(events_path, "r") as f:
                    count = sum(1 for _ in f)
                events_path.unlink()
                self._counters.pop(task_id, None)
                return count
            return 0

    async def cleanup_old_events(self, max_age_hours: int = 24) -> int:
        """Delete events older than specified hours."""
        cutoff = datetime.utcnow().timestamp() - (max_age_hours * 3600)
        deleted_count = 0

        for events_file in self.base_path.rglob("*_events.jsonl"):
            try:
                # Read and filter
                with open(events_file, "r") as f:
                    lines = f.readlines()

                new_lines = []
                for line in lines:
                    try:
                        event = json.loads(line)
                        event_time = datetime.fromisoformat(event.get("_timestamp", ""))
                        if event_time.timestamp() > cutoff:
                            new_lines.append(line)
                        else:
                            deleted_count += 1
                    except (json.JSONDecodeError, ValueError):
                        # Keep malformed lines for safety
                        new_lines.append(line)

                # Write back
                with open(events_file, "w") as f:
                    f.writelines(new_lines)

            except Exception:
                continue

        return deleted_count
