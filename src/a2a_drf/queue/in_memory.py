"""In-memory queue backend for A2A-DRF (development/testing only)."""

import asyncio
import contextlib
from collections import defaultdict
from collections.abc import AsyncIterator
from typing import Any

from a2a_drf.queue.base import EventQueue


class InMemoryQueue(EventQueue):
    """In-memory event queue for development and testing.

    Note: This queue is not suitable for production as it:
    - Loses all events on restart
    - Only works within a single process
    - Has no persistence
    """

    def __init__(self):
        self._channels: dict[str, list[dict]] = defaultdict(list)
        self._subscribers: dict[str, list[asyncio.Queue]] = defaultdict(list)
        self._event_counter = 0
        self._closed = False

    async def publish(
        self,
        task_id: str,
        event: Any,
    ) -> None:
        """Publish event to in-memory channel."""
        if self._closed:
            raise RuntimeError("Queue is closed")

        self._event_counter += 1
        event_id = str(self._event_counter)
        event_with_id = {
            **event,
            "_event_id": event_id,
            "_id": event_id,  # Backward compatibility for older consumers.
            "_timestamp": asyncio.get_event_loop().time(),
        }

        self._channels[task_id].append(event_with_id)

        if len(self._channels[task_id]) > 100:
            self._channels[task_id] = self._channels[task_id][-100:]

        for queue in self._subscribers[task_id]:
            with contextlib.suppress(Exception):
                await queue.put(event_with_id)

    async def subscribe(
        self, task_id: str, last_event_id: str | None = None
    ) -> AsyncIterator[dict[str, Any]]:  # type: ignore[override]
        """Subscribe to events on in-memory channel."""
        if self._closed:
            raise RuntimeError("Queue is closed")

        queue = asyncio.Queue(maxsize=100)
        self._subscribers[task_id].append(queue)

        try:
            # Replay from in-memory buffer when requested.
            if last_event_id is not None:
                last_event_num = self._parse_event_number(last_event_id)
                for event in self._channels.get(task_id, []):
                    if self._parse_event_number(event.get("_event_id", "0")) > last_event_num:
                        yield event

            while not self._closed:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=1.0)
                    yield event

                    if event.get("type") in [
                        "task.completed",
                        "task.failed",
                        "task.canceled",
                    ]:
                        return

                except asyncio.TimeoutError:
                    continue

        finally:
            if task_id in self._subscribers and queue in self._subscribers[task_id]:
                self._subscribers[task_id].remove(queue)

    @property
    def supports_replay(self) -> bool:
        """In-memory queue supports replay from the in-process event buffer."""
        return True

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

    @staticmethod
    def _parse_event_number(value: Any) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0
