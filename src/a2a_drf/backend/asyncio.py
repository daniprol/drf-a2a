"""Asyncio task execution backend."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, Optional, Set

from a2a.types import Message, Task, TaskState, TaskStatus

from a2a_drf.backend.base import AgentExecutor, TaskBackend
from a2a_drf.storage.base import TaskStorage

logger = logging.getLogger(__name__)


class AsyncioTaskBackend(TaskBackend):
    """In-process async task execution backend."""

    def __init__(
        self,
        storage: TaskStorage,
        queue: Any = None,
        executor: Optional[Any] = None,
    ):
        super().__init__(storage=storage, queue=queue)
        self.executor = executor
        self._tasks: Dict[str, asyncio.Task[Any]] = {}
        self._cancel_requests: Set[str] = set()

    async def submit_task(self, task: Task, message: Message, executor: AgentExecutor) -> None:
        """Submit task for immediate async execution."""
        task_id = task.id
        logger.info("Submitting task %s for async execution", task_id)

        # Some direct backend users submit without persisting first.
        existing = await self.storage.get_task(task_id)
        if existing is None:
            await self.storage.save_task(task)

        async def run_task() -> None:
            try:
                await self._update_task_status(task_id, TaskStatus(state=TaskState.working))

                # Check if cancellation was requested before task actually started.
                if task_id in self._cancel_requests:
                    await self._update_task_status(task_id, TaskStatus(state=TaskState.canceled))
                    return

                result = await executor.execute(message)

                if task_id in self._cancel_requests:
                    await self._update_task_status(task_id, TaskStatus(state=TaskState.canceled))
                    return

                await self._update_task_status(
                    task_id,
                    TaskStatus(
                        state=TaskState.completed,
                        message=result if isinstance(result, Message) else None,
                    ),
                )
                logger.info("Task %s completed successfully", task_id)

            except asyncio.CancelledError:
                logger.info("Task %s cancelled", task_id)
                await self._update_task_status(task_id, TaskStatus(state=TaskState.canceled))
                raise
            except Exception as e:
                logger.exception("Task %s failed", task_id)
                await self._update_task_status(
                    task_id,
                    TaskStatus(
                        state=TaskState.failed,
                        message=Message(
                            message_id=f"{task_id}:error",
                            role="agent",
                            parts=[{"type": "text", "text": str(e)}],
                        ),
                    ),
                )
            finally:
                self._tasks.pop(task_id, None)
                self._cancel_requests.discard(task_id)

        asyncio_task = asyncio.create_task(run_task())
        self._tasks[task_id] = asyncio_task

    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a running task."""
        self._cancel_requests.add(task_id)

        asyncio_task = self._tasks.get(task_id)
        if asyncio_task and not asyncio_task.done():
            asyncio_task.cancel()
            try:
                await asyncio_task
            except asyncio.CancelledError:
                pass
            return True

        task = await self.storage.get_task(task_id)
        if not task:
            return False

        if task.status.state not in {TaskState.submitted, TaskState.working}:
            return False

        await self._update_task_status(task_id, TaskStatus(state=TaskState.canceled))
        return True

    async def get_task_status(self, task_id: str) -> Optional[TaskStatus]:
        """Get current task status."""
        task = await self.storage.get_task(task_id)
        return task.status if task else None
