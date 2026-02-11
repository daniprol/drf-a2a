"""Storage backends for A2A-DRF."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
import json

from a2a_drf.types import Task, TaskStatus


class TaskStorage(ABC):
    """Abstract base class for task storage backends."""

    @abstractmethod
    async def save_task(self, task: Task) -> None:
        """Save or update task."""
        pass

    @abstractmethod
    async def get_task(self, task_id: str) -> Optional[Task]:
        """Get task by ID."""
        pass

    @abstractmethod
    async def list_tasks(self, context_id: Optional[str] = None) -> List[Task]:
        """List tasks, optionally filtered by context."""
        pass

    @abstractmethod
    async def delete_task(self, task_id: str) -> None:
        """Delete task."""
        pass

    def task_to_dict(self, task: Task) -> Dict[str, Any]:
        """Convert Task to dictionary."""
        return {
            "id": task.id,
            "status": {
                "state": task.status.state,
                "message": task.status.message,
                "progress": task.status.progress,
                "metadata": task.status.metadata,
            },
            "artifacts": task.artifacts or [],
            "context_id": task.context_id,
            "metadata": task.metadata,
            "created_at": task.created_at.isoformat() if task.created_at else None,
            "updated_at": task.updated_at.isoformat() if task.updated_at else None,
        }

    def dict_to_task(self, data: Dict[str, Any]) -> Task:
        """Convert dictionary to Task."""
        status_data = data.get("status", {})
        return Task(
            id=data["id"],
            status=TaskStatus(
                state=status_data.get("state", "submitted"),
                message=status_data.get("message"),
                progress=status_data.get("progress"),
                metadata=status_data.get("metadata"),
            ),
            artifacts=data.get("artifacts"),
            context_id=data.get("context_id"),
            metadata=data.get("metadata"),
        )
