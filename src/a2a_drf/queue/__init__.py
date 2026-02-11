"""Queue backends for A2A-DRF."""

from a2a_drf.queue.base import (
    EventQueue,
    InMemoryEventQueue,
    StoredEventQueue,
)

# Optional backends are conditionally exported
try:
    from a2a_drf.queue.redis_streams import RedisEventQueue

    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    RedisEventQueue = None  # type: ignore

try:
    from a2a_drf.queue.django_eventstream import (
        DjangoEventStreamQueue,
        DjangoEventStreamStoredQueue,
    )

    EVENTSTREAM_AVAILABLE = True
except ImportError:
    EVENTSTREAM_AVAILABLE = False
    DjangoEventStreamQueue = None  # type: ignore
    DjangoEventStreamStoredQueue = None  # type: ignore

__all__ = [
    # Base classes
    "EventQueue",
    "InMemoryEventQueue",
    "StoredEventQueue",
]

if REDIS_AVAILABLE:
    __all__.append("RedisEventQueue")

if EVENTSTREAM_AVAILABLE:
    __all__.extend(
        [
            "DjangoEventStreamQueue",
            "DjangoEventStreamStoredQueue",
        ]
    )
