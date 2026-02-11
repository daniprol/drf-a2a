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

    async def publish(self, channel: str, event: Dict[str, Any]) -> None:
        """Publish event to in-memory channel."""
        self._event_counter += 1
        event_with_id = {
            **event,
            "_id": str(self._event_counter),
            "_timestamp": asyncio.get_event_loop().time(),
        }

        self._channels[channel].append(event_with_id)

        # Keep only last 100 events per channel
        if len(self._channels[channel]) > 100:
            self._channels[channel] = self._channels[channel][-100:]

        # Notify all subscribers
        for queue in self._subscribers[channel]:
            try:
                await queue.put(event_with_id)
            except Exception:
                # Subscriber queue might be full or closed
                pass

    async def subscribe(
        self, channel: str, last_id: Optional[str] = None
    ) -> AsyncIterator[Dict[str, Any]]:
        """Subscribe to events on in-memory channel."""
        queue = asyncio.Queue(maxsize=100)
        self._subscribers[channel].append(queue)

        try:
            # Replay events from last_id if provided
            if last_id and channel in self._channels:
                for event in self._channels[channel]:
                    if event.get("_id", "0") > last_id:
                        yield event

            # Listen for new events
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=1.0)
                    yield event

                    # Check if this is a terminal event
                    if event_type := event.get("type"):
                        if event_type in ["task.completed", "task.failed", "task.canceled"]:
                            return

                except asyncio.TimeoutError:
                    continue

        finally:
            # Cleanup subscriber
            if channel in self._subscribers and queue in self._subscribers[channel]:
                self._subscribers[channel].remove(queue)

    def clear(self):
        """Clear all channels and subscribers (useful for testing)."""
        self._channels.clear()
        self._subscribers.clear()
        self._event_counter = 0
