"""Queue backends for A2A-DRF."""

from a2a_drf.queue.base import EventQueue
from a2a_drf.queue.in_memory import InMemoryEventQueue

try:
    from a2a_drf.queue.redis_streams import RedisEventQueue

    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    RedisEventQueue = None

try:
    from a2a_drf.queue.django_eventstream import DjangoEventStreamQueue

    EVENTSTREAM_AVAILABLE = True
except ImportError:
    EVENTSTREAM_AVAILABLE = False
    DjangoEventStreamQueue = None

__all__ = ["EventQueue", "InMemoryEventQueue"]

if REDIS_AVAILABLE:
    __all__.append("RedisEventQueue")

if EVENTSTREAM_AVAILABLE:
    __all__.append("DjangoEventStreamQueue")
