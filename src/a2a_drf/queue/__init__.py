"""Event queue backends for A2A-DRF."""

from a2a_drf.queue.base import EventQueue, InMemoryEventQueue, StoredEventQueue
from a2a_drf.queue.in_memory import InMemoryQueue

try:
    from a2a_drf.queue.django_eventstream import (
        DjangoEventStreamQueue,
        DjangoEventStreamStoredQueue,
    )
except Exception:  # pragma: no cover - optional dependency.
    DjangoEventStreamQueue = None  # type: ignore[assignment]
    DjangoEventStreamStoredQueue = None  # type: ignore[assignment]

try:
    from a2a_drf.queue.redis_streams import RedisEventQueue
except Exception:  # pragma: no cover - optional dependency.
    RedisEventQueue = None  # type: ignore[assignment]

__all__ = [
    "DjangoEventStreamQueue",
    "DjangoEventStreamStoredQueue",
    "EventQueue",
    "InMemoryEventQueue",
    "InMemoryQueue",
    "RedisEventQueue",
    "StoredEventQueue",
]
