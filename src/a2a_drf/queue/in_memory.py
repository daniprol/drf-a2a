"""In-memory queue backend for A2A-DRF (development/testing only)."""

import asyncio
from typing import Any, Dict, AsyncIterator, Optional, List
from collections import defaultdict

from a2a_drf.queue.base import EventQueue


class InMemoryQueue(EventQueue):
    """In-memory event queue for development and testing.

    Note: This queue is not suitable for production as it:
    - Loses all events on restart
    - Only works within a single process
    - Has no persistence
    """

    def __init__(self):
        self._channels: Dict[str, List[Dict]] = defaultdict(list)
        self._subscribers: Dict[str, List[asyncio.Queue]] = defaultdict(list)
        self._event_counter = 0
        self._closed = False

    async def publish(
        self,
        task_id: str,
        event: Any,
    ) -> None:
        """Publish event to in-memory channel."""
        self._event_counter += 1
        event_with_id = {
            **event,
            "_id": str(self._event_counter),
            "_timestamp": asyncio.get_event_loop().time(),
        }

        self._channels[task_id].append(event_with_id)

        if len(self._channels[task_id]) > 100:
            self._channels[task_id] = self._channels[task_id][-100:]

        for queue in self._subscribers[task_id]:
            try:
                await queue.put(event_with_id)
            except Exception:
                pass

    async def subscribe(
        self, task_id: str, last_event_id: Optional[str] = None
    ) -> AsyncIterator[Dict[str, Any]]:  # type: ignore[override]
        """Subscribe to events on in-memory channel."""
        if last_event_id is not None:
            raise ValueError(
                "InMemoryQueue does not support event replay. "
                "Use a queue with storage backend for replay capability."
            )

        queue = asyncio.Queue(maxsize=100)
        self._subscribers[task_id].append(queue)

        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=1.0)
                    yield event

                    if event_type := event.get("type"):
                        if event_type in ["task.completed", "task.failed", "task.canceled"]:
                            return

                except asyncio.TimeoutError:
                    continue

        finally:
            if task_id in self._subscribers and queue in self._subscribers[task_id]:
                self._subscribers[task_id].remove(queue)

    @property
    def supports_replay(self) -> bool:
        """In-memory queue does not support replay."""
        return False

    async def close(self) -> None:
        """Close the queue and cleanup resources."""
        self._closed = True
        self._channels.clear()
        self._subscribers.clear()

    def clear(self):
        """Clear all channels and subscribers (useful for testing)."""
        self._channels.clear()
        self._subscribers.clear()
        self._event_counter = 0
