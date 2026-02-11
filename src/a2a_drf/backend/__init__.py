"""Backend package for A2A-DRF task execution."""

from a2a_drf.backend.base import TaskBackend, AsyncioTaskBackend
from a2a_drf.backend.celery import CeleryTaskBackend, CeleryStorageBackend
from a2a_drf.backend.temporal import (
    TemporalTaskBackend,
    A2AWorkflow,
    execute_a2a_activity,
)

__all__ = [
    # Base
    "TaskBackend",
    "AsyncioTaskBackend",
    # Celery
    "CeleryTaskBackend",
    "CeleryStorageBackend",
    # Temporal
    "TemporalTaskBackend",
    "A2AWorkflow",
    "execute_a2a_activity",
]
