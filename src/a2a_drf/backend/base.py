"""Task execution backends for A2A-DRF."""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Callable
import asyncio
import logging

logger = logging.getLogger(__name__)


class TaskBackend(ABC):
    """Abstract base class for task execution backends."""

    @abstractmethod
    async def submit_task(self, task_id: str, message: Dict[str, Any], handler: Any) -> None:
        """Submit task for execution.

        Args:
            task_id: Unique task identifier
            message: The task message
            handler: Agent executor or callable that processes the task
        """
        pass

    @abstractmethod
    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a running task.

        Args:
            task_id: Task to cancel

        Returns:
            True if cancelled successfully
        """
        pass

    @abstractmethod
    async def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get current status of a task.

        Args:
            task_id: Task to query

        Returns:
            Task status dict or None if not found
        """
        pass


class AsyncioTaskBackend(TaskBackend):
    """In-process asyncio-based task execution backend.

    Best for: Development, testing, single-node deployments
    """

    def __init__(self):
        self._tasks: Dict[str, asyncio.Task] = {}
        self._status: Dict[str, Dict[str, Any]] = {}

    async def submit_task(self, task_id: str, message: Dict[str, Any], handler: Any) -> None:
        """Submit task for async execution."""

        async def run_task():
            try:
                self._status[task_id] = {"state": "working", "progress": 0}

                if asyncio.iscoroutinefunction(handler.execute):
                    result = await handler.execute(message)
                else:
                    result = handler.execute(message)

                self._status[task_id] = {"state": "completed", "result": result, "progress": 100}
            except asyncio.CancelledError:
                self._status[task_id] = {"state": "canceled"}
                raise
            except Exception as e:
                logger.exception(f"Task {task_id} failed")
                self._status[task_id] = {"state": "failed", "error": str(e)}
            finally:
                self._tasks.pop(task_id, None)

        task = asyncio.create_task(run_task())
        self._tasks[task_id] = task

    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a running task."""
        task = self._tasks.get(task_id)
        if task and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            self._status[task_id] = {"state": "canceled"}
            return True
        return False

    async def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get task status."""
        return self._status.get(task_id)
