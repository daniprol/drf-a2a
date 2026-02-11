"""Task backends for A2A-DRF."""

from a2a_drf.backend.asyncio import AsyncioTaskBackend
from a2a_drf.backend.base import AgentExecutor, TaskBackend

try:
    from a2a_drf.backend.celery import CeleryResultBackendStorage, CeleryTaskBackend
except Exception:  # pragma: no cover - optional dependency.
    CeleryTaskBackend = None  # type: ignore[assignment]
    CeleryResultBackendStorage = None  # type: ignore[assignment]

try:
    from a2a_drf.backend.temporal import TemporalTaskBackend
except Exception:  # pragma: no cover - optional dependency.
    TemporalTaskBackend = None  # type: ignore[assignment]

__all__ = [
    "AgentExecutor",
    "AsyncioTaskBackend",
    "CeleryResultBackendStorage",
    "CeleryTaskBackend",
    "TaskBackend",
    "TemporalTaskBackend",
]
