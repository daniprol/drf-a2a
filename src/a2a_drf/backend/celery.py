"""Celery backend for A2A task execution."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, Optional

from a2a.types import Message, Task, TaskState, TaskStatus

from a2a_drf.backend.base import AgentExecutor, TaskBackend
from a2a_drf.storage.base import TaskStorage

try:
    from celery import Celery
    from celery.result import AsyncResult
    from celery.states import FAILURE, PENDING, REVOKED, STARTED, SUCCESS

    CELERY_AVAILABLE = True
except ImportError:  # pragma: no cover - optional dependency
    CELERY_AVAILABLE = False
    Celery = Any  # type: ignore[assignment]
    AsyncResult = None  # type: ignore[assignment]
    PENDING = "PENDING"
    STARTED = "STARTED"
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    REVOKED = "REVOKED"

logger = logging.getLogger(__name__)


def _map_celery_state(state: str) -> TaskState:
    state_map = {
        PENDING: TaskState.submitted,
        STARTED: TaskState.working,
        SUCCESS: TaskState.completed,
        FAILURE: TaskState.failed,
        REVOKED: TaskState.canceled,
    }
    return state_map.get(state, TaskState.unknown)


class CeleryTaskBackend(TaskBackend):
    """Celery-based distributed task execution backend."""

    def __init__(
        self,
        storage: TaskStorage,
        celery_app: Celery,
        queue: Any = None,
        task_name: str = "a2a_drf.execute_task",
        use_result_backend: bool = False,
    ):
        if not CELERY_AVAILABLE:
            raise ImportError(
                "Celery is required for CeleryTaskBackend. "
                "Install with: pip install a2a-drf[celery]"
            )

        super().__init__(storage=storage, queue=queue)
        self.celery = celery_app
        self.task_name = task_name
        self.use_result_backend = use_result_backend
        self._register_task()

    def _register_task(self) -> None:
        """Register the A2A execution task with Celery."""

        @self.celery.task(bind=True, name=self.task_name)
        def execute_a2a_task(
            celery_task_instance: Any,
            task_id: str,
            message_data: dict,
            executor_module: str,
            executor_class: str,
        ):
            import importlib

            module = importlib.import_module(executor_module)
            executor_cls = getattr(module, executor_class)
            executor = executor_cls()
            message = Message.model_validate(message_data)

            async def run() -> Dict[str, Any]:
                try:
                    if not self.use_result_backend:
                        await self._update_task_status(task_id, TaskStatus(state=TaskState.working))

                    if hasattr(celery_task_instance, "is_aborted") and celery_task_instance.is_aborted():
                        if not self.use_result_backend:
                            await self._update_task_status(task_id, TaskStatus(state=TaskState.canceled))
                        return {"state": TaskState.canceled.value}

                    result = await executor.execute(message)
                    if not self.use_result_backend:
                        await self._update_task_status(
                            task_id,
                            TaskStatus(
                                state=TaskState.completed,
                                message=result if isinstance(result, Message) else None,
                            ),
                        )

                    return {
                        "state": TaskState.completed.value,
                        "result": result.model_dump() if hasattr(result, "model_dump") else result,
                    }
                except Exception as exc:  # pragma: no cover - worker path
                    logger.exception("Celery task %s failed", task_id)
                    if not self.use_result_backend:
                        await self._update_task_status(
                            task_id,
                            TaskStatus(
                                state=TaskState.failed,
                                message=Message(
                                    message_id=f"{task_id}:error",
                                    role="agent",
                                    parts=[{"type": "text", "text": str(exc)}],
                                ),
                            ),
                        )
                    return {"state": TaskState.failed.value, "error": str(exc)}

            return asyncio.run(run())

        self._execute_task = execute_a2a_task

    @staticmethod
    def _get_celery_task_id(task_id: str, task: Task | None) -> str:
        if task and task.metadata:
            if metadata_task_id := task.metadata.get("_celery_task_id"):
                return str(metadata_task_id)
        return task_id

    async def submit_task(self, task: Task, message: Message, executor: AgentExecutor) -> None:
        """Submit task to Celery queue."""
        existing = await self.storage.get_task(task.id)
        if existing is None:
            await self.storage.save_task(task)

        executor_class = executor.__class__
        message_data = message.model_dump(by_alias=True)

        celery_result = self._execute_task.delay(
            task.id,
            message_data,
            executor_class.__module__,
            executor_class.__name__,
        )

        updated_task = task.model_copy(
            update={
                "metadata": {
                    **(task.metadata or {}),
                    "_celery_task_id": celery_result.id,
                }
            }
        )
        await self.storage.save_task(updated_task)

        logger.info("Submitted task %s to Celery (celery_id=%s)", task.id, celery_result.id)

    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a Celery task."""
        task = await self.storage.get_task(task_id)
        if not task:
            return False

        celery_task_id = self._get_celery_task_id(task_id, task)
        result = AsyncResult(celery_task_id, app=self.celery)
        if _map_celery_state(result.state) in {TaskState.completed, TaskState.failed, TaskState.canceled}:
            return False

        try:
            result.revoke(terminate=True)
        except Exception:
            logger.exception("Failed revoking celery task %s", celery_task_id)
            return False

        await self._update_task_status(task_id, TaskStatus(state=TaskState.canceled))
        return True

    async def get_task_status(self, task_id: str) -> Optional[TaskStatus]:
        """Get Celery task status."""
        task = await self.storage.get_task(task_id)

        if task is None and not self.use_result_backend:
            return None

        celery_task_id = self._get_celery_task_id(task_id, task)

        try:
            result = AsyncResult(celery_task_id, app=self.celery)
            return TaskStatus(state=_map_celery_state(result.state))
        except Exception:
            logger.exception("Failed to read celery status for %s", celery_task_id)
            return task.status if task else None


class CeleryResultBackendStorage(TaskStorage):
    """TaskStorage implementation using Celery's result backend."""

    def __init__(self, celery_app: Celery):
        if not CELERY_AVAILABLE:
            raise ImportError("Celery is required for CeleryResultBackendStorage")

        self.celery = celery_app
        self._tasks: Dict[str, Task] = {}

    async def save_task(self, task: Task) -> None:
        self._tasks[task.id] = task

    async def get_task(self, task_id: str) -> Optional[Task]:
        if task_id in self._tasks:
            return self._tasks[task_id]

        result = AsyncResult(task_id, app=self.celery)
        task_state = _map_celery_state(result.state)

        task = Task(
            id=task_id,
            context_id=task_id,
            status=TaskStatus(state=task_state),
            metadata={
                "_celery_task_id": task_id,
                "_celery_state": result.state,
                "_celery_result": result.result if hasattr(result, "result") else None,
                "_celery_traceback": result.traceback if hasattr(result, "traceback") else None,
            },
        )
        return task

    async def update_task_status(self, task_id: str, status: TaskStatus) -> None:
        task = self._tasks.get(task_id)
        if task is None:
            return
        task.status = status

    async def add_artifact(self, task_id: str, artifact: Any) -> None:
        task = self._tasks.get(task_id)
        if task is None:
            return
        artifacts = list(task.artifacts or [])
        artifacts.append(artifact)
        task.artifacts = artifacts

    async def list_tasks(self, context_id: Optional[str] = None, limit: int = 100, offset: int = 0):
        tasks = list(self._tasks.values())
        if context_id:
            tasks = [t for t in tasks if t.context_id == context_id]
        return tasks[offset : offset + limit]

    async def delete_task(self, task_id: str) -> bool:
        if task_id in self._tasks:
            del self._tasks[task_id]
            return True
        return False
