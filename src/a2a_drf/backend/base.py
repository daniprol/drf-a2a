"""Task execution backends for A2A-DRF.

This module provides abstract base classes and implementations for executing
A2A tasks using different backends (asyncio, Celery, TemporalIO).
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Callable, TYPE_CHECKING
import asyncio
import logging

from a2a.types import Task, TaskStatus, TaskState, Message

if TYPE_CHECKING:
    from a2a_drf.storage.base import TaskStorage

logger = logging.getLogger(__name__)


class AgentExecutor(ABC):
    """Abstract base class for agent executors.

    An agent executor is responsible for processing A2A messages and
    producing task results. It is called by TaskBackend implementations.
    """

    @abstractmethod
    async def execute(self, message: Message) -> Any:
        """Execute the agent logic for a message.

        Args:
            message: The A2A message to process.

        Returns:
            The result of the execution (can be any type).
        """
        raise NotImplementedError

    @abstractmethod
    async def cancel(self) -> None:
        """Cancel the current execution.

        This should be implemented to gracefully stop processing.
        """
        raise NotImplementedError


class TaskBackend(ABC):
    """Abstract base class for task execution backends.

    Task backends are responsible for:
    1. Submitting tasks for execution
    2. Tracking task status
    3. Cancelling tasks
    4. Updating task status in storage
    """

    def __init__(self, storage: "TaskStorage"):
        """Initialize the backend with storage.

        Args:
            storage: TaskStorage backend for persisting task state.
        """
        self.storage = storage

    @abstractmethod
    async def submit_task(self, task: Task, message: Message, executor: AgentExecutor) -> None:
        """Submit a task for execution.

        Args:
            task: The task to execute.
            message: The message that triggered the task.
            executor: The agent executor to run.
        """
        raise NotImplementedError

    @abstractmethod
    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a running task.

        Args:
            task_id: The task to cancel.

        Returns:
            True if the task was cancelled, False otherwise.
        """
        raise NotImplementedError

    @abstractmethod
    async def get_task_status(self, task_id: str) -> Optional[TaskStatus]:
        """Get the current status of a task.

        Args:
            task_id: The task to query.

        Returns:
            The task status, or None if not found.
        """
        raise NotImplementedError

    async def _update_task_status(self, task_id: str, status: TaskStatus) -> None:
        """Helper to update task status in storage.

        Args:
            task_id: The task to update.
            status: The new status.
        """
        try:
            await self.storage.update_task_status(task_id, status)
        except Exception as e:
            logger.error(f"Failed to update task status: {e}")


class AsyncioTaskBackend(TaskBackend):
    """In-process asyncio-based task execution backend.

    Best for: Development, testing, single-node deployments

    This backend runs tasks in asyncio tasks within the same process.
    Tasks are lost if the process restarts.

    Example:
        ```python
        from a2a_drf.backend.asyncio import AsyncioTaskBackend
        from a2a_drf.storage.django import DjangoTaskStorage

        storage = DjangoTaskStorage()
        backend = AsyncioTaskBackend(storage)
        ```
    """

    def __init__(self, storage: "TaskStorage"):
        super().__init__(storage)
        self._tasks: Dict[str, asyncio.Task] = {}
        self._cancellations: set = set()

    async def submit_task(self, task: Task, message: Message, executor: AgentExecutor) -> None:
        """Submit task for async execution."""
        task_id = task.id

        async def run_task():
            try:
                # Update status to working
                await self._update_task_status(task_id, TaskStatus(state=TaskState.WORKING))

                # Execute the agent
                result = await executor.execute(message)

                # Check if cancelled during execution
                if task_id in self._cancellations:
                    await self._update_task_status(task_id, TaskStatus(state=TaskState.CANCELED))
                    return

                # Update to completed
                await self._update_task_status(
                    task_id,
                    TaskStatus(
                        state=TaskState.COMPLETED,
                        message=result if isinstance(result, Message) else None,
                    ),
                )

            except asyncio.CancelledError:
                await self._update_task_status(task_id, TaskStatus(state=TaskState.CANCELED))
                raise
            except Exception as e:
                logger.exception(f"Task {task_id} failed")
                await self._update_task_status(
                    task_id,
                    TaskStatus(
                        state=TaskState.FAILED,
                        message=Message(role="agent", parts=[{"type": "text", "text": str(e)}]),
                    ),
                )
            finally:
                self._tasks.pop(task_id, None)
                self._cancellations.discard(task_id)

        # Create and track the task
        asyncio_task = asyncio.create_task(run_task())
        self._tasks[task_id] = asyncio_task

    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a running task."""
        task = self._tasks.get(task_id)

        if task and not task.done():
            task.cancel()
            self._cancellations.add(task_id)

            try:
                await task
            except asyncio.CancelledError:
                pass

            return True

        return False

    async def get_task_status(self, task_id: str) -> Optional[TaskStatus]:
        """Get task status."""
        task = await self.storage.get_task(task_id)
        return task.status if task else None
