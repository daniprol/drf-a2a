"""Django EventStream queue backend for A2A-DRF.

This module provides integration with django-eventstream for SSE support.
It supports both direct event streaming (no replay) and stored events (with replay).
"""

import asyncio
import logging
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any

from a2a.types import TaskArtifactUpdateEvent, TaskStatusUpdateEvent

from a2a_drf.queue.base import EventQueue, StoredEventQueue

if TYPE_CHECKING:
    from a2a_drf.storage.base import EventStorage

try:
    from django_eventstream import send_event

    EVENTSTREAM_AVAILABLE = True
except ImportError:
    EVENTSTREAM_AVAILABLE = False
    send_event = None  # type: ignore

logger = logging.getLogger(__name__)


class DjangoEventStreamQueue(EventQueue):
    """Django EventStream-based event queue.

    This queue integrates with django-eventstream for SSE support.
    It can operate in two modes:

    1. Direct mode (default): Events are sent directly via django-eventstream
       without persistence. Does not support replay.

    2. Stored mode: Events are persisted to an EventStorage backend before
       being sent via django-eventstream. Supports replay.

    Example (Direct mode - no replay):
        ```python
        from a2a_drf.queue.django_eventstream import DjangoEventStreamQueue

        queue = DjangoEventStreamQueue(channel_prefix="a2a")
        ```

    Example (Stored mode - with replay):
        ```python
        from a2a_drf.queue.django_eventstream import DjangoEventStreamQueue
        from a2a_drf.storage.django import DjangoEventStorage

        storage = DjangoEventStorage()
        queue = DjangoEventStreamQueue(
            channel_prefix="a2a",
            event_storage=storage  # Enables replay
        )
        ```
    """

    def __init__(self, channel_prefix: str = "a2a", event_storage: EventStorage | None = None):
        """Initialize Django EventStream queue.

        Args:
            channel_prefix: Prefix for event channels.
            event_storage: Optional EventStorage for replay support.
                          If provided, enables replay capability.
        """
        if not EVENTSTREAM_AVAILABLE:
            raise ImportError(
                "django-eventstream is required for DjangoEventStreamQueue. "
                "Install with: pip install a2a-drf[eventstream]"
            )

        self.channel_prefix = channel_prefix
        self.event_storage = event_storage
        self._has_storage = event_storage is not None

        # For testing/internal subscription (not used for actual SSE)
        self._test_subscribers: dict[str, asyncio.Queue] = {}

    def _get_channel_name(self, task_id: str) -> str:
        """Get the channel name for a task."""
        return f"{self.channel_prefix}-{task_id}"

    async def publish(
        self,
        task_id: str,
        event: TaskStatusUpdateEvent | TaskArtifactUpdateEvent | dict[str, Any],
    ) -> None:
        """Publish an event via django-eventstream.

        If storage is configured, the event is stored before publishing.
        """
        # Convert to dict if needed
        if hasattr(event, "model_dump"):
            event_data = event.model_dump(by_alias=True)
        else:
            event_data = dict(event)

        # Store event if storage is configured
        if self._has_storage:
            try:
                event_id = await self.event_storage.save_event(task_id, event_data)
                event_data["_event_id"] = event_id
                event_data["_stored"] = True
            except Exception as e:
                logger.error(f"Failed to store event: {e}")
                # Continue to publish even if storage fails

        # Publish via django-eventstream
        channel = self._get_channel_name(task_id)
        event_type = event_data.get("type", "update")

        try:
            # django-eventstream's send_event is synchronous
            import asyncio

            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,  # Default executor
                lambda: send_event(channel, event_type, event_data),
            )

            # Also notify test subscribers
            if task_id in self._test_subscribers:
                await self._test_subscribers[task_id].put(event_data)

        except Exception as e:
            logger.error(f"Failed to publish via django-eventstream: {e}")
            raise

    async def subscribe(
        self, task_id: str, last_event_id: str | None = None
    ) -> AsyncIterator[dict[str, Any]]:
        """Subscribe to events for a task.

        Note: This method is primarily for testing/internal use.
        For actual SSE streaming, use django-eventstream's URL routing.

        Raises:
            ValueError: If last_event_id is provided but storage is not configured.
        """
        # Replay stored events if requested
        if last_event_id is not None:
            if not self._has_storage:
                raise ValueError(
                    "Cannot replay events: no storage backend configured. "
                    "Initialize DjangoEventStreamQueue with event_storage to enable replay."
                )

            async for event in self.event_storage.get_events_since(task_id, last_event_id):
                yield event

        # For live events in test mode, use internal queue
        # In production, clients connect directly via django-eventstream URLs
        if task_id not in self._test_subscribers:
            self._test_subscribers[task_id] = asyncio.Queue()

        queue = self._test_subscribers[task_id]

        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=1.0)
                    yield event
                except asyncio.TimeoutError:
                    continue
        except asyncio.CancelledError:
            # Clean up subscriber
            if task_id in self._test_subscribers:
                del self._test_subscribers[task_id]
            raise

    @property
    def supports_replay(self) -> bool:
        """Whether replay is supported (requires storage backend)."""
        return self._has_storage

    async def close(self) -> None:
        """Close the queue."""
        self._test_subscribers.clear()

    def get_stream_url(self, task_id: str) -> str:
        """Get the SSE stream URL for a task.

        This is a helper for clients to know where to connect.
        The actual URL routing must be configured in Django URLs.

        Args:
            task_id: The task ID.

        Returns:
            The relative URL path for the SSE stream.
        """
        channel = self._get_channel_name(task_id)
        return f"/events/{channel}/"


class DjangoEventStreamStoredQueue(StoredEventQueue):
    """Django EventStream queue that requires storage (always supports replay).

    This is a convenience class that always requires an EventStorage backend,
    ensuring replay is always available.

    Example:
        ```python
        from a2a_drf.queue.django_eventstream import DjangoEventStreamStoredQueue
        from a2a_drf.storage.django import DjangoEventStorage

        storage = DjangoEventStorage()
        queue = DjangoEventStreamStoredQueue(
            event_storage=storage,
            channel_prefix="a2a"
        )
        ```
    """

    def __init__(self, event_storage: "EventStorage", channel_prefix: str = "a2a"):
        """Initialize with required storage.

        Args:
            event_storage: Required EventStorage backend.
            channel_prefix: Prefix for event channels.

        Raises:
            ValueError: If event_storage is not provided.
        """
        if not EVENTSTREAM_AVAILABLE:
            raise ImportError(
                "django-eventstream is required. Install with: pip install a2a-drf[eventstream]"
            )

        if event_storage is None:
            raise ValueError("event_storage is required for DjangoEventStreamStoredQueue")

        super().__init__(event_storage)
        self.channel_prefix = channel_prefix
        self._test_subscribers: dict[str, asyncio.Queue] = {}

    def _get_channel_name(self, task_id: str) -> str:
        """Get the channel name for a task."""
        return f"{self.channel_prefix}-{task_id}"

    async def _publish_to_subscribers(self, task_id: str, event_data: dict[str, Any]) -> None:
        """Publish event via django-eventstream."""
        channel = self._get_channel_name(task_id)
        event_type = event_data.get("type", "update")

        try:
            import asyncio

            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, lambda: send_event(channel, event_type, event_data))

            # Notify test subscribers
            if task_id in self._test_subscribers:
                await self._test_subscribers[task_id].put(event_data)

        except Exception as e:
            logger.error(f"Failed to publish via django-eventstream: {e}")
            raise

    async def _subscribe_live(self, task_id: str) -> AsyncIterator[dict[str, Any]]:
        """Subscribe to live events (test mode only)."""
        if task_id not in self._test_subscribers:
            self._test_subscribers[task_id] = asyncio.Queue()

        queue = self._test_subscribers[task_id]

        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=1.0)
                    yield event
                except asyncio.TimeoutError:
                    continue
        except asyncio.CancelledError:
            if task_id in self._test_subscribers:
                del self._test_subscribers[task_id]
            raise

    async def close(self) -> None:
        """Close the queue."""
        self._test_subscribers.clear()

    @property
    def supports_replay(self) -> bool:
        """Always supports replay (storage is required)."""
        return True
