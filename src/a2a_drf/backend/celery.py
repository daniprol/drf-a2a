"""Celery backend for A2A task execution."""

from typing import Any, Dict, Optional
import logging

try:
    from celery import Celery, Task as CeleryTask
    from celery.result import AsyncResult

    CELERY_AVAILABLE = True
except ImportError:
    CELERY_AVAILABLE = False

from a2a_drf.backend.base import TaskBackend

logger = logging.getLogger(__name__)


class CeleryTaskBackend(TaskBackend):
    """Celery-based distributed task execution backend.

    Best for: Production, distributed systems, horizontal scaling

    Example:
        ```python
        from celery import Celery
        from a2a_drf.backend.celery import CeleryTaskBackend

        celery_app = Celery('a2a_tasks')
        celery_app.config_from_object({
            'broker_url': 'redis://localhost:6379/0',
            'result_backend': 'redis://localhost:6379/0',
        })

        backend = CeleryTaskBackend(celery_app)
        ```
    """

    def __init__(self, celery_app: Any, task_name: str = "a2a_drf.execute_task"):
        """Initialize Celery backend.

        Args:
            celery_app: Configured Celery application
            task_name: Name for the A2A task in Celery
        """
        if not CELERY_AVAILABLE:
            raise ImportError("Celery is required. Install with: pip install celery")

        self.celery = celery_app
        self.task_name = task_name
        self._register_task()

    def _register_task(self) -> None:
        """Register the A2A execution task with Celery."""

        @self.celery.task(bind=True, name=self.task_name)
        def execute_a2a_task(task_instance, task_id: str, message: dict, handler_path: str):
            """Execute A2A task via Celery."""
            import importlib

            # Import and instantiate handler
            module_path, class_name = handler_path.rsplit(".", 1)
            module = importlib.import_module(module_path)
            handler_class = getattr(module, class_name)
            handler = handler_class()

            try:
                # Execute task
                if hasattr(handler, "execute"):
                    result = handler.execute(message)
                else:
                    result = handler(message)

                return {"state": "completed", "result": result, "task_id": task_id}
            except Exception as e:
                logger.exception(f"Celery task {task_id} failed")
                return {"state": "failed", "error": str(e), "task_id": task_id}

        self._execute_task = execute_a2a_task

    async def submit_task(self, task_id: str, message: Dict[str, Any], handler: Any) -> None:
        """Submit task to Celery queue."""
        # Get handler import path
        handler_class = handler.__class__
        handler_path = f"{handler_class.__module__}.{handler_class.__name__}"

        # Queue task asynchronously
        self._execute_task.delay(task_id, message, handler_path)
        logger.info(f"Submitted task {task_id} to Celery")

    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a Celery task."""
        # Note: In Celery, we need to track the celery task ID separately
        # For now, this is a best-effort cancellation
        # In production, you'd want to store the celery task ID in your storage backend
        result = AsyncResult(task_id)

        if result and result.state in ["PENDING", "RECEIVED", "STARTED"]:
            result.revoke(terminate=True)
            return True
        return False

    async def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get Celery task status."""
        result = AsyncResult(task_id)

        if not result:
            return None

        state_map = {
            "PENDING": "submitted",
            "RECEIVED": "submitted",
            "STARTED": "working",
            "SUCCESS": "completed",
            "FAILURE": "failed",
            "REVOKED": "canceled",
            "RETRY": "working",
        }

        return {
            "state": state_map.get(result.state, "unknown"),
            "result": result.result if result.successful() else None,
            "error": str(result.result) if result.failed() else None,
        }


class CeleryStorageBackend:
    """Celery result backend integration for task storage.

    Uses Celery's result backend to store and retrieve task results.
    """

    def __init__(self, celery_app: Any):
        """Initialize with Celery app.

        Args:
            celery_app: Configured Celery application with result backend
        """
        if not CELERY_AVAILABLE:
            raise ImportError("Celery is required")

        self.celery = celery_app

    async def get_result(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get task result from Celery result backend."""
        result = AsyncResult(task_id, app=self.celery)

        if result.ready():
            if result.successful():
                return {"state": "completed", "result": result.result}
            else:
                return {"state": "failed", "error": str(result.result)}

        return {"state": "working"}
