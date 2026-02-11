"""Asyncio-based synchronous/async task execution backend.

This is the default, simplest backend for A2A task execution.
Tasks are executed in-process using asyncio.
"""

from typing import Any, Dict, Optional
import asyncio
import logging

from a2a.types import Task, TaskStatus, TaskState, Message
from a2a_drf.backend.base import TaskBackend, AgentExecutor
from a2a_drf.storage.base import TaskStorage

logger = logging.getLogger(__name__)


class AsyncioTaskBackend(TaskBackend):
    """In-process async task execution backend.

    Best for: Development, simple deployments, testing, single-server deployments

    This backend executes tasks directly in the current asyncio event loop.
    Tasks run synchronously within the async context but don't block other requests.

    Example:
        ```python
        from a2a_drf.backend.asyncio import AsyncioTaskBackend
        from a2a_drf.storage.in_memory import InMemoryTaskStorage

        storage = InMemoryTaskStorage()
        backend = AsyncioTaskBackend(storage=storage)
        ```

    For synchronous executors, wrap with `asyncio.to_thread()`:
        ```python
        class SyncExecutor(AgentExecutor):
            async def execute(self, message: Message) -> Message:
                # This runs in a thread pool
                result = do_sync_work()
                return Message(...)
        ```
    """

    def __init__(
        self,
        storage: TaskStorage,
        executor: Optional[Any] = None,
    ):
        """Initialize asyncio backend.

        Args:
            storage: TaskStorage for persisting task state.
            executor: Optional concurrent.futures Executor for blocking calls.
        """
        super().__init__(storage)
        self.executor = executor

    async def submit_task(self, task: Task, message: Message, executor: AgentExecutor) -> None:
        """Submit task for immediate async execution.

        Args:
            task: Task to execute.
            message: Message triggering the task.
            executor: AgentExecutor to handle execution.
        """
        task_id = task.id
        logger.info(f"Submitting task {task_id} for async execution")

        # Create asyncio task for execution
        asyncio.create_task(self._execute_with_storage(task, message, executor))

    async def _execute_with_storage(
        self, task: Task, message: Message, executor: AgentExecutor
    ) -> None:
        """Execute task with automatic storage updates.

        Args:
            task: Task to execute.
            message: Message triggering the task.
            executor: AgentExecutor to handle execution.
        """
        task_id = task.id

        try:
            # Update status to working
            await self.storage.update_task_status(task_id, TaskStatus(state=TaskState.WORKING))

            # Check if task was canceled before starting
            current_task = await self.storage.get_task(task_id)
            if current_task and current_task.status.state == TaskState.CANCELED:
                logger.info(f"Task {task_id} was canceled before execution")
                return

            # Execute the task
            result = await executor.execute(message)

            # Update status to completed
            await self.storage.update_task_status(
                task_id,
                TaskStatus(
                    state=TaskState.COMPLETED,
                    message=result if isinstance(result, Message) else None,
                ),
            )

            logger.info(f"Task {task_id} completed successfully")

        except asyncio.CancelledError:
            logger.info(f"Task {task_id} was canceled")
            await self.storage.update_task_status(task_id, TaskStatus(state=TaskState.CANCELED))

        except Exception as e:
            logger.exception(f"Task {task_id} failed: {e}")
            await self.storage.update_task_status(
                task_id,
                TaskStatus(
                    state=TaskState.FAILED,
                    message=Message(role="agent", parts=[{"type": "text", "text": str(e)}]),
                ),
            )

    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a running task.

        Args:
            task_id: ID of task to cancel.

        Returns:
            True if task was canceled, False otherwise.
        """
        task = await self.storage.get_task(task_id)

        if not task:
            return False

        # Can only cancel submitted or working tasks
        if task.status.state not in [TaskState.SUBMITTED, TaskState.WORKING]:
            return False

        await self.storage.update_task_status(task_id, TaskStatus(state=TaskState.CANCELED))

        logger.info(f"Task {task_id} canceled")
        return True

    async def get_task_status(self, task_id: str) -> Optional[TaskStatus]:
        """Get current task status.

        Args:
            task_id: ID of task to check.

        Returns:
            TaskStatus or None if task not found.
        """
        task = await self.storage.get_task(task_id)
        return task.status if task else None
