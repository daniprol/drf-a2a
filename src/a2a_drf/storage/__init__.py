"""Storage backends for A2A-DRF."""

from a2a_drf.storage.base import (
    TaskStorage,
    EventStorage,
    InMemoryTaskStorage,
    InMemoryEventStorage,
    FileBasedTaskStorage,
    FileBasedEventStorage,
)

# Django storage is conditionally exported
try:
    from a2a_drf.storage.django import (
        DjangoTaskStorage,
        DjangoEventStorage,
        DjangoStorage,  # Backward compat
        A2ATaskModel,
        A2AEventModel,
    )

    DJANGO_AVAILABLE = True
except ImportError:
    DJANGO_AVAILABLE = False
    DjangoTaskStorage = None
    DjangoEventStorage = None
    DjangoStorage = None
    A2ATaskModel = None
    A2AEventModel = None

__all__ = [
    # Base classes
    "TaskStorage",
    "EventStorage",
    # In-memory backends
    "InMemoryTaskStorage",
    "InMemoryEventStorage",
    # File-based backends
    "FileBasedTaskStorage",
    "FileBasedEventStorage",
]

if DJANGO_AVAILABLE:
    __all__.extend(
        [
            # Django backends
            "DjangoTaskStorage",
            "DjangoEventStorage",
            "DjangoStorage",
            # Django models
            "A2ATaskModel",
            "A2AEventModel",
        ]
    )
