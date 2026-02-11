"""Event queue backends for A2A-DRF.

This module provides abstract base classes and implementations for event queues
used in SSE streaming. Queues can optionally support event replay through
EventStorage backends.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, AsyncIterator, Optional, Union
import asyncio
import json
from datetime import datetime

from a2a.types import TaskStatusUpdateEvent, TaskArtifactUpdateEvent


class EventQueue(ABC):
    """Abstract base class for event queue backends.

    Event queues are used to publish and subscribe to task events for SSE streaming.
    Different implementations offer different capabilities (e.g., replay support).
    """

    @abstractmethod
    async def publish(
        self,
        task_id: str,
        event: Union[TaskStatusUpdateEvent, TaskArtifactUpdateEvent, Dict[str, Any]],
    ) -> None:
        """Publish an event to the queue.

        Args:
            task_id: The task ID this event belongs to.
            event: The event to publish (pydantic model or dict).
        """
        raise NotImplementedError

    @abstractmethod
    async def subscribe(
        self, task_id: str, last_event_id: Optional[str] = None
    ) -> AsyncIterator[Dict[str, Any]]:
        """Subscribe to events for a task.

        Args:
            task_id: The task ID to subscribe to.
            last_event_id: If provided, replay events after this ID (if supported).

        Yields:
            Event dictionaries.

        Raises:
            ValueError: If last_event_id is provided but replay is not supported.
        """
        raise NotImplementedError

    @property
    @abstractmethod
    def supports_replay(self) -> bool:
        """Whether this queue supports event replay from a specific point.

        Returns:
            True if the queue can replay events from a specific event ID,
            False otherwise.
        """
        raise NotImplementedError

    @abstractmethod
    async def close(self) -> None:
        """Close the queue and cleanup resources."""
        raise NotImplementedError


class InMemoryEventQueue(EventQueue):
    """In-memory event queue for development and testing.

    This queue keeps events in memory and does not support replay.
    All events are lost when the process restarts.
    """

    def __init__(self):
        self._subscriptions: Dict[str, list] = {}
        self._lock = asyncio.Lock()
        self._closed = False

    async def publish(
        self,
        task_id: str,
        event: Union[TaskStatusUpdateEvent, TaskArtifactUpdateEvent, Dict[str, Any]],
    ) -> None:
        """Publish an event to the queue."""
        if self._closed:
            raise RuntimeError("Queue is closed")

        # Convert to dict if needed
        if hasattr(event, "model_dump"):
            event_data = event.model_dump(by_alias=True)
        else:
            event_data = dict(event)

        async with self._lock:
            if task_id in self._subscriptions:
                for queue in self._subscriptions[task_id]:
                    try:
                        await queue.put(event_data)
                    except Exception:
                        # Queue might be closed
                        pass

    async def subscribe(
        self, task_id: str, last_event_id: Optional[str] = None
    ) -> AsyncIterator[Dict[str, Any]]:
        """Subscribe to events for a task."""
        if self._closed:
            raise RuntimeError("Queue is closed")

        if last_event_id is not None:
            raise ValueError(
                "InMemoryEventQueue does not support event replay. "
                "Use a queue with storage backend for replay capability."
            )

        queue = asyncio.Queue()

        async with self._lock:
            if task_id not in self._subscriptions:
                self._subscriptions[task_id] = []
            self._subscriptions[task_id].append(queue)

        try:
            while not self._closed:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=1.0)
                    yield event
                except asyncio.TimeoutError:
                    continue
        finally:
            async with self._lock:
                if task_id in self._subscriptions:
                    try:
                        self._subscriptions[task_id].remove(queue)
                    except ValueError:
                        pass

    @property
    def supports_replay(self) -> bool:
        """In-memory queue does not support replay."""
        return False

    async def close(self) -> None:
        """Close the queue."""
        self._closed = True
        async with self._lock:
            # Clear all subscriptions
            for queues in self._subscriptions.values():
                for queue in queues:
                    while not queue.empty():
                        try:
                            queue.get_nowait()
                        except asyncio.QueueEmpty:
                            break
            self._subscriptions.clear()


class StoredEventQueue(EventQueue, ABC):
    """Abstract base class for event queues with storage support.

    This class combines event publishing with event storage to enable
    replay functionality. Subclasses must implement the actual
    subscription mechanism.
    """

    def __init__(self, event_storage: "EventStorage" = None):
        """Initialize with optional event storage.

        Args:
            event_storage: Storage backend for persisting events.
                          If None, behaves like InMemoryEventQueue.
        """
        self.event_storage = event_storage
        self._has_storage = event_storage is not None

    async def publish(
        self,
        task_id: str,
        event: Union[TaskStatusUpdateEvent, TaskArtifactUpdateEvent, Dict[str, Any]],
    ) -> None:
        """Publish an event, optionally storing it."""
        # Convert to dict if needed
        if hasattr(event, "model_dump"):
            event_data = event.model_dump(by_alias=True)
        else:
            event_data = dict(event)

        # Store event if storage is configured
        if self._has_storage:
            event_id = await self.event_storage.save_event(task_id, event_data)
            event_data["_event_id"] = event_id
            event_data["_stored"] = True

        # Publish to subscribers
        await self._publish_to_subscribers(task_id, event_data)

    @abstractmethod
    async def _publish_to_subscribers(self, task_id: str, event_data: Dict[str, Any]) -> None:
        """Publish event to active subscribers.

        Args:
            task_id: The task ID.
            event_data: The event data to publish.
        """
        raise NotImplementedError

    async def subscribe(
        self, task_id: str, last_event_id: Optional[str] = None
    ) -> AsyncIterator[Dict[str, Any]]:
        """Subscribe to events with optional replay."""
        # Replay stored events if requested
        if last_event_id is not None and self._has_storage:
            async for event in self.event_storage.get_events_since(task_id, last_event_id):
                yield event
        elif last_event_id is not None and not self._has_storage:
            raise ValueError("Cannot replay events: no storage backend configured")

        # Continue with live events
        async for event in self._subscribe_live(task_id):
            yield event

    @abstractmethod
    async def _subscribe_live(self, task_id: str) -> AsyncIterator[Dict[str, Any]]:
        """Subscribe to live events.

        Args:
            task_id: The task ID to subscribe to.

        Yields:
            Live events as they occur.
        """
        raise NotImplementedError

    @property
    def supports_replay(self) -> bool:
        """Supports replay if storage is configured."""
        return self._has_storage

    @abstractmethod
    async def close(self) -> None:
        """Close the queue."""
        raise NotImplementedError
