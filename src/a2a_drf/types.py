"""Type definitions and protocols for A2A-DRF."""

from typing import Any, Dict, List, Optional, Protocol, AsyncIterator
from dataclasses import dataclass
from datetime import datetime


@dataclass
class TaskSubmission:
    """Task submission data."""

    task_id: str
    message: Dict[str, Any]
    context_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    push_notification: Optional[Dict[str, Any]] = None


@dataclass
class TaskStatus:
    """Task status information."""

    state: str
    message: Optional[str] = None
    progress: Optional[int] = None
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class Task:
    """Task representation."""

    id: str
    status: TaskStatus
    artifacts: Optional[List[Dict[str, Any]]] = None
    context_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


# Protocol definitions for dependency injection


class TaskStorageProtocol(Protocol):
    """Protocol for task storage backends."""

    async def save_task(self, task: Task) -> None:
        """Save or update task."""
        ...

    async def get_task(self, task_id: str) -> Optional[Task]:
        """Get task by ID."""
        ...

    async def list_tasks(self, context_id: Optional[str] = None) -> List[Task]:
        """List tasks, optionally filtered by context."""
        ...

    async def delete_task(self, task_id: str) -> None:
        """Delete task."""
        ...


class EventQueueProtocol(Protocol):
    """Protocol for event queue backends."""

    async def publish(self, channel: str, event: Dict[str, Any]) -> None:
        """Publish event to channel."""
        ...

    async def subscribe(
        self, channel: str, last_id: Optional[str] = None
    ) -> AsyncIterator[Dict[str, Any]]:
        """Subscribe to events on channel."""
        ...


class TaskBackendProtocol(Protocol):
    """Protocol for task execution backends."""

    async def submit_task(self, task_id: str, message: Dict[str, Any], handler: Any) -> None:
        """Submit task for execution."""
        ...

    async def cancel_task(self, task_id: str) -> bool:
        """Cancel running task."""
        ...


class AgentExecutorProtocol(Protocol):
    """Protocol for agent executors."""

    async def execute(self, message: Dict[str, Any]) -> Any:
        """Execute agent logic."""
        ...

    async def cancel(self) -> None:
        """Cancel execution."""
        ...
