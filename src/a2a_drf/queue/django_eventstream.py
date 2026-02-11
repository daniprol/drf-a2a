"""Django EventStream queue backend for A2A-DRF."""

from typing import Any, Dict, AsyncIterator, Optional
import asyncio

try:
    from django_eventstream import send_event

    DJANGO_EVENTSTREAM_AVAILABLE = True
except ImportError:
    DJANGO_EVENTSTREAM_AVAILABLE = False

from a2a_drf.queue.base import EventQueue


class DjangoEventStreamQueue(EventQueue):
    """Queue using django-eventstream for SSE.

    Note: Subscription is handled by django-eventstream's built-in views,
    so the subscribe method here raises NotImplementedError.
    """

    def __init__(self):
        if not DJANGO_EVENTSTREAM_AVAILABLE:
            raise ImportError(
                "django-eventstream is required for DjangoEventStreamQueue. "
                "Install with: pip install django-eventstream"
            )

    async def publish(self, channel: str, event: Dict[str, Any]) -> None:
        """Publish event via django-eventstream."""
        event_type = event.get("type", "message")

        # django-eventstream is synchronous, so run in executor
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            send_event,
            channel,  # Channel name
            event_type,  # Event type
            event,  # Event data
        )

    async def subscribe(
        self, channel: str, last_id: Optional[str] = None
    ) -> AsyncIterator[Dict[str, Any]]:
        """Subscribe is handled by django-eventstream's views.

        This method exists for API compatibility but should not be called directly.
        Use the EventStreamView from django_eventstream.urls instead.
        """
        raise NotImplementedError(
            "DjangoEventStreamQueue does not support direct subscription. "
            "Use django_eventstream.views.events for SSE subscription."
        )
