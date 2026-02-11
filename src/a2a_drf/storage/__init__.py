"""Storage backends for A2A-DRF."""

from a2a_drf.storage.base import (
    TaskStorage,
    EventStorage,
    InMemoryTaskStorage,
    InMemoryEventStorage,
)

# Django storage is conditionally exported
try:
    from a2a_drf.storage.django import (
        DjangoTaskStorage,
        DjangoEventStorage,
        A2ATaskModel,
        A2AEventModel,
    )

    DJANGO_AVAILABLE = True
except ImportError:
    DJANGO_AVAILABLE = False
    DjangoTaskStorage = None
    DjangoEventStorage = None
    A2ATaskModel = None
    A2AEventModel = None

__all__ = [
    # Base classes
    "TaskStorage",
    "EventStorage",
    # In-memory backends
    "InMemoryTaskStorage",
    "InMemoryEventStorage",
]

if DJANGO_AVAILABLE:
    __all__.extend(
        [
            # Django backends
            "DjangoTaskStorage",
            "DjangoEventStorage",
            # Django models
            "A2ATaskModel",
            "A2AEventModel",
        ]
    )
