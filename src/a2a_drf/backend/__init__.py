"""Task backends for A2A-DRF.

Provides different backends for executing A2A tasks.
"""

from a2a_drf.backend.base import TaskBackend, AgentExecutor
from a2a_drf.backend.asyncio import AsyncioTaskBackend

__all__ = [
    "TaskBackend",
    "AgentExecutor",
    "AsyncioTaskBackend",
]
