"""Task execution backends for A2A-DRF."""

from a2a_drf.backend.base import (
    TaskBackend,
    AgentExecutor,
    AsyncioTaskBackend,
)

# Optional backends are conditionally exported
try:
    from a2a_drf.backend.celery import (
        CeleryTaskBackend,
        CeleryResultBackendStorage,
    )

    CELERY_AVAILABLE = True
except ImportError:
    CELERY_AVAILABLE = False
    CeleryTaskBackend = None  # type: ignore
    CeleryResultBackendStorage = None  # type: ignore

try:
    from a2a_drf.backend.temporal import (
        TemporalTaskBackend,
        A2AWorkflow,
        execute_a2a_activity,
    )

    TEMPORAL_AVAILABLE = True
except ImportError:
    TEMPORAL_AVAILABLE = False
    TemporalTaskBackend = None  # type: ignore
    A2AWorkflow = None  # type: ignore
    execute_a2a_activity = None  # type: ignore

__all__ = [
    # Base classes
    "TaskBackend",
    "AgentExecutor",
    "AsyncioTaskBackend",
]

if CELERY_AVAILABLE:
    __all__.extend(
        [
            "CeleryTaskBackend",
            "CeleryResultBackendStorage",
        ]
    )

if TEMPORAL_AVAILABLE:
    __all__.extend(
        [
            "TemporalTaskBackend",
            "A2AWorkflow",
            "execute_a2a_activity",
        ]
    )
