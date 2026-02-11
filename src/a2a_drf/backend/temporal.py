"""TemporalIO backend for A2A task execution."""

from __future__ import annotations

import inspect
import logging
from datetime import timedelta
from typing import Any, Dict, Optional

from a2a.types import Message, Task, TaskState, TaskStatus

from a2a_drf.backend.base import AgentExecutor, TaskBackend
from a2a_drf.storage.base import TaskStorage

try:
    from temporalio.client import Client as TemporalClient
    from temporalio.common import WorkflowIDReusePolicy

    TEMPORAL_AVAILABLE = True
except ImportError:  # pragma: no cover - optional dependency
    TEMPORAL_AVAILABLE = False
    TemporalClient = Any  # type: ignore[assignment]
    WorkflowIDReusePolicy = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)


def _map_temporal_state(status_name: str) -> TaskState:
    state_map = {
        "RUNNING": TaskState.working,
        "COMPLETED": TaskState.completed,
        "FAILED": TaskState.failed,
        "CANCELED": TaskState.canceled,
        "CANCELLED": TaskState.canceled,
        "TERMINATED": TaskState.canceled,
        "TIMED_OUT": TaskState.failed,
    }
    return state_map.get(status_name, TaskState.unknown)


class TemporalTaskBackend(TaskBackend):
    """TemporalIO-based durable task execution backend."""

    def __init__(
        self,
        storage: TaskStorage,
        client: TemporalClient,
        queue: Any = None,
        task_queue: str = "a2a-tasks",
        workflow_name: str = "A2AWorkflow",
        workflow_id_reuse_policy: Any = None,
    ):
        if not TEMPORAL_AVAILABLE:
            raise ImportError("TemporalIO is required. Install with: pip install temporalio")

        super().__init__(storage=storage, queue=queue)
        self.client = client
        self.task_queue = task_queue
        self.workflow_name = workflow_name
        self.workflow_id_reuse_policy = workflow_id_reuse_policy

        if self.workflow_id_reuse_policy is None and WorkflowIDReusePolicy is not None:
            # Safer default for production semantics: prevent accidental duplicate IDs.
            self.workflow_id_reuse_policy = getattr(WorkflowIDReusePolicy, "REJECT_DUPLICATE", None)

    @staticmethod
    def _get_workflow_id(task_id: str, task: Task | None) -> str:
        if task and task.metadata:
            if workflow_id := task.metadata.get("_temporal_workflow_id"):
                return str(workflow_id)
        return task_id

    async def submit_task(self, task: Task, message: Message, executor: AgentExecutor) -> None:
        """Submit a task as a Temporal workflow execution."""
        existing = await self.storage.get_task(task.id)
        if existing is None:
            await self.storage.save_task(task)

        workflow_id = self._get_workflow_id(task.id, task)

        updated_task = task.model_copy(
            update={
                "metadata": {
                    **(task.metadata or {}),
                    "_temporal_workflow_id": workflow_id,
                }
            }
        )
        await self.storage.save_task(updated_task)

        start_kwargs: Dict[str, Any] = {
            "id": workflow_id,
            "task_queue": self.task_queue,
            "args": (
                message.model_dump(by_alias=True),
                executor.__class__.__module__,
                executor.__class__.__name__,
            ),
        }
        if self.workflow_id_reuse_policy is not None:
            start_kwargs["id_reuse_policy"] = self.workflow_id_reuse_policy

        await self.client.start_workflow(self.workflow_name, **start_kwargs)
        logger.info("Started Temporal workflow for task %s (workflow_id=%s)", task.id, workflow_id)

    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a Temporal workflow."""
        task = await self.storage.get_task(task_id)
        if not task:
            return False

        workflow_id = self._get_workflow_id(task_id, task)
        try:
            handle = self.client.get_workflow_handle(workflow_id)
            await handle.cancel()
            await self._update_task_status(task_id, TaskStatus(state=TaskState.canceled))
            return True
        except Exception:
            logger.exception("Failed to cancel Temporal workflow %s", workflow_id)
            return False

    async def get_task_status(self, task_id: str) -> Optional[TaskStatus]:
        """Get Temporal workflow status."""
        task = await self.storage.get_task(task_id)
        workflow_id = self._get_workflow_id(task_id, task)

        try:
            handle = self.client.get_workflow_handle(workflow_id)
            description = await handle.describe()
            return TaskStatus(state=_map_temporal_state(description.status.name))
        except Exception:
            logger.exception("Failed to get Temporal workflow status for %s", workflow_id)
            return task.status if task else None


class A2AWorkflow:
    """Example Temporal workflow for A2A task execution."""

    @staticmethod
    async def run(message: Dict[str, Any], handler_module: str, handler_class: str) -> Dict[str, Any]:
        """Execute A2A task inside a Temporal workflow context."""
        from temporalio import workflow

        return await workflow.execute_activity(
            "execute_a2a_activity",
            args=(message, handler_module, handler_class),
            start_to_close_timeout=timedelta(minutes=30),
        )


async def execute_a2a_activity(
    message: Dict[str, Any], handler_module: str, handler_class: str
) -> Dict[str, Any]:
    """Temporal activity to execute A2A task."""
    import importlib

    module = importlib.import_module(handler_module)
    handler_cls = getattr(module, handler_class)
    handler = handler_cls()

    try:
        if hasattr(handler, "execute"):
            result = handler.execute(message)
        else:
            result = handler(message)

        if inspect.isawaitable(result):
            result = await result

        return {"state": "completed", "result": result}
    except Exception as exc:  # pragma: no cover - worker path
        logger.exception("Temporal activity failed")
        return {"state": "failed", "error": str(exc)}
