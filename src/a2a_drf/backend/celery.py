"""Celery backend for A2A task execution."""

from typing import Any, Dict, Optional
import logging
import asyncio

from a2a.types import Task, TaskStatus, TaskState, Message
from a2a_drf.backend.base import TaskBackend, AgentExecutor
from a2a_drf.storage.base import TaskStorage

try:
    from celery import Celery, Task as CeleryTask
    from celery.result import AsyncResult
    from celery.states import PENDING, SUCCESS, FAILURE, REVOKED, STARTED

    CELERY_AVAILABLE = True
except ImportError:
    CELERY_AVAILABLE = False
    Celery = None
    AsyncResult = None

logger = logging.getLogger(__name__)


class CeleryTaskBackend(TaskBackend):
    """Celery-based distributed task execution backend.

    Best for: Production, distributed systems, horizontal scaling

    This backend submits tasks to a Celery queue for distributed execution.
    It supports both normal storage backends and Celery's result backend
    for task state management.

    Configuration Options:

    1. Normal mode (default): Uses provided TaskStorage for all state
    2. Result backend mode: Uses Celery's result backend for task storage
       (only available when using Celery workers)

    Example (Normal mode):
        ```python
        from celery import Celery
        from a2a_drf.backend.celery import CeleryTaskBackend
        from a2a_drf.storage.django import DjangoTaskStorage

        celery_app = Celery('a2a_tasks')
        storage = DjangoTaskStorage()

        backend = CeleryTaskBackend(
            storage=storage,
            celery_app=celery_app,
            use_result_backend=False  # Use Django storage
        )
        ```

    Example (Result backend mode):
        ```python
        from celery import Celery
        from a2a_drf.backend.celery import CeleryTaskBackend
        from a2a_drf.storage.django import DjangoTaskStorage

        celery_app = Celery(
            'a2a_tasks',
            backend='redis://localhost:6379/1',  # Result backend
            broker='redis://localhost:6379/0'
        )
        storage = DjangoTaskStorage()  # Still needed for artifacts/history

        backend = CeleryTaskBackend(
            storage=storage,
            celery_app=celery_app,
            use_result_backend=True  # Use Celery for status
        )
        ```
    """

    def __init__(
        self,
        storage: TaskStorage,
        celery_app: Celery,
        task_name: str = "a2a_drf.execute_task",
        use_result_backend: bool = False,
    ):
        """Initialize Celery backend.

        Args:
            storage: TaskStorage for task artifacts and metadata.
            celery_app: Configured Celery application.
            task_name: Name for the A2A execution task.
            use_result_backend: Whether to use Celery's result backend
                               for task status tracking.
        """
        if not CELERY_AVAILABLE:
            raise ImportError(
                "Celery is required for CeleryTaskBackend. "
                "Install with: pip install a2a-drf[celery]"
            )

        super().__init__(storage)
        self.celery = celery_app
        self.task_name = task_name
        self.use_result_backend = use_result_backend

        # Register the Celery task
        self._register_task()

    def _register_task(self) -> None:
        """Register the A2A execution task with Celery."""

        @self.celery.task(bind=True, name=self.task_name)
        def execute_a2a_task(
            celery_task_instance,
            task_id: str,
            message_data: dict,
            executor_module: str,
            executor_class: str,
        ):
            """Execute A2A task via Celery worker."""
            import importlib
            import asyncio

            # Import and instantiate executor
            module = importlib.import_module(executor_module)
            ExecutorClass = getattr(module, executor_class)
            executor = ExecutorClass()

            # Reconstruct message
            from a2a.types import Message

            message = Message.model_validate(message_data)

            async def run():
                try:
                    # Update status to working
                    if not self.use_result_backend:
                        await self._update_task_status(task_id, TaskStatus(state=TaskState.WORKING))

                    # Check for cancellation
                    if celery_task_instance.is_aborted():
                        return {"state": TaskState.CANCELED.value}

                    # Execute
                    result = await executor.execute(message)

                    # Update status
                    if not self.use_result_backend:
                        await self._update_task_status(
                            task_id,
                            TaskStatus(
                                state=TaskState.COMPLETED,
                                message=result if isinstance(result, Message) else None,
                            ),
                        )

                    return {
                        "state": TaskState.COMPLETED.value,
                        "result": result.model_dump() if hasattr(result, "model_dump") else result,
                    }

                except Exception as e:
                    logger.exception(f"Celery task {task_id} failed")
                    if not self.use_result_backend:
                        await self._update_task_status(
                            task_id,
                            TaskStatus(
                                state=TaskState.FAILED,
                                message=Message(
                                    role="agent", parts=[{"type": "text", "text": str(e)}]
                                ),
                            ),
                        )
                    return {"state": TaskState.FAILED.value, "error": str(e)}

            # Run async function in sync context
            return asyncio.run(run())

        self._execute_task = execute_a2a_task

    async def submit_task(self, task: Task, message: Message, executor: AgentExecutor) -> None:
        """Submit task to Celery queue."""
        task_id = task.id

        # Get executor import path
        executor_class = executor.__class__
        executor_path = f"{executor_class.__module__}.{executor_class.__name__}"

        # Serialize message
        message_data = message.model_dump(by_alias=True)

        # Queue task
        celery_result = self._execute_task.delay(
            task_id, message_data, executor_class.__module__, executor_class.__name__
        )

        # Store Celery task ID if using result backend
        if self.use_result_backend:
            # We could store the celery task ID in metadata
            task.metadata = task.metadata or {}
            task.metadata["_celery_task_id"] = celery_result.id
            await self.storage.save_task(task)

        logger.info(f"Submitted task {task_id} to Celery (celery_id: {celery_result.id})")

    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a Celery task."""
        # Get the Celery task ID
        task = await self.storage.get_task(task_id)

        if not task:
            return False

        celery_task_id = None
        if self.use_result_backend and task.metadata:
            celery_task_id = task.metadata.get("_celery_task_id")

        if celery_task_id:
            # Revoke by Celery task ID
            result = AsyncResult(celery_task_id, app=self.celery)
            if result.state in [PENDING, STARTED]:
                result.revoke(terminate=True)
                await self._update_task_status(task_id, TaskStatus(state=TaskState.CANCELED))
                return True

        return False

    async def get_task_status(self, task_id: str) -> Optional[TaskStatus]:
        """Get Celery task status."""
        if not self.use_result_backend:
            # Use normal storage
            task = await self.storage.get_task(task_id)
            return task.status if task else None

        # Use Celery result backend
        task = await self.storage.get_task(task_id)
        if not task:
            return None

        celery_task_id = task.metadata.get("_celery_task_id") if task.metadata else None

        if celery_task_id:
            result = AsyncResult(celery_task_id, app=self.celery)

            state_map = {
                PENDING: TaskState.SUBMITTED,
                STARTED: TaskState.WORKING,
                SUCCESS: TaskState.COMPLETED,
                FAILURE: TaskState.FAILED,
                REVOKED: TaskState.CANCELED,
            }

            return TaskStatus(state=state_map.get(result.state, TaskState.UNKNOWN))

        return task.status if task else None


class CeleryResultBackendStorage(TaskStorage):
    """TaskStorage implementation using Celery's result backend.

    This storage uses Celery's result backend for task state management.
    It's designed to work with CeleryTaskBackend when use_result_backend=True.

    Note: This storage is read-only for task status. Task creation and
    artifact storage still require a writable storage backend.

    Example:
        ```python
        from celery import Celery
        from a2a_drf.backend.celery import (
            CeleryTaskBackend,
            CeleryResultBackendStorage
        )

        celery_app = Celery(
            'a2a_tasks',
            backend='redis://localhost:6379/1',
            broker='redis://localhost:6379/0'
        )

        # Use Celery result backend for status
        storage = CeleryResultBackendStorage(celery_app)
        backend = CeleryTaskBackend(
            storage=storage,
            celery_app=celery_app,
            use_result_backend=True
        )
        ```
    """

    def __init__(self, celery_app: Celery):
        """Initialize with Celery app.

        Args:
            celery_app: Configured Celery application with result backend.
        """
        if not CELERY_AVAILABLE:
            raise ImportError("Celery is required for CeleryResultBackendStorage")

        self.celery = celery_app
        self._tasks: Dict[str, Task] = {}  # Local cache

    async def save_task(self, task: Task) -> None:
        """Save task (stores in local cache only)."""
        self._tasks[task.id] = task

    async def get_task(self, task_id: str) -> Optional[Task]:
        """Get task from Celery result backend."""
        # First check local cache
        if task_id in self._tasks:
            return self._tasks[task_id]

        # Try to get from Celery
        celery_task_id = task_id  # In this implementation, they match
        result = AsyncResult(celery_task_id, app=self.celery)

        if not result:
            return None

        # Build Task from result
        from a2a.types import TaskStatus, TaskState

        state_map = {
            PENDING: TaskState.SUBMITTED,
            STARTED: TaskState.WORKING,
            SUCCESS: TaskState.COMPLETED,
            FAILURE: TaskState.FAILED,
            REVOKED: TaskState.CANCELED,
        }

        status = TaskStatus(state=state_map.get(result.state, TaskState.UNKNOWN))

        task = Task(
            id=task_id,
            status=status,
            metadata={
                "_celery_state": result.state,
                "_celery_result": result.result if result.successful() else None,
                "_celery_traceback": result.traceback if result.failed() else None,
            },
        )

        return task

    async def update_task_status(self, task_id: str, status: TaskStatus) -> None:
        """Update task status (no-op for result backend)."""
        # Celery result backend is updated by the worker
        pass

    async def add_artifact(self, task_id: str, artifact: Any) -> None:
        """Add artifact (no-op for result backend)."""
        # Celery result backend doesn't support artifacts
        pass

    async def list_tasks(self, context_id: Optional[str] = None, limit: int = 100, offset: int = 0):
        """List tasks (returns cached tasks only)."""
        tasks = list(self._tasks.values())

        if context_id:
            tasks = [t for t in tasks if t.context_id == context_id]

        return tasks[offset : offset + limit]

    async def delete_task(self, task_id: str) -> bool:
        """Delete task from cache."""
        if task_id in self._tasks:
            del self._tasks[task_id]
            return True
        return False
