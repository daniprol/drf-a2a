"""TemporalIO backend for A2A task execution."""

from typing import Any, Dict, Optional
import logging

try:
    from temporalio.client import Client as TemporalClient
    from temporalio.worker import Worker as TemporalWorker

    TEMPORAL_AVAILABLE = True
except ImportError:
    TEMPORAL_AVAILABLE = False

from a2a_drf.backend.base import TaskBackend

logger = logging.getLogger(__name__)


class TemporalTaskBackend(TaskBackend):
    """TemporalIO-based durable task execution backend.

    Best for: Complex workflows, long-running tasks, event-driven architectures,
              mission-critical applications requiring durability and observability.

    Example:
        ```python
        from temporalio.client import Client
        from a2a_drf.backend.temporal import TemporalTaskBackend

        temporal_client = await Client.connect("localhost:7233")
        backend = TemporalTaskBackend(temporal_client, task_queue="a2a-tasks")
        ```
    """

    def __init__(
        self, client: Any, task_queue: str = "a2a-tasks", workflow_name: str = "A2AWorkflow"
    ):
        """Initialize Temporal backend.

        Args:
            client: TemporalIO client instance
            task_queue: Temporal task queue name
            workflow_name: Name for the A2A workflow
        """
        if not TEMPORAL_AVAILABLE:
            raise ImportError("TemporalIO is required. Install with: pip install temporalio")

        self.client = client
        self.task_queue = task_queue
        self.workflow_name = workflow_name

    async def submit_task(self, task_id: str, message: Dict[str, Any], handler: Any) -> None:
        """Submit task as Temporal workflow execution."""
        from temporalio.common import WorkflowIDReusePolicy

        # Start workflow execution
        handle = await self.client.start_workflow(
            self.workflow_name,
            id=task_id,
            task_queue=self.task_queue,
            args=(message, handler.__class__.__module__, handler.__class__.__name__),
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE,
        )

        logger.info(f"Started Temporal workflow for task {task_id}")

    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a Temporal workflow."""
        try:
            handle = self.client.get_workflow_handle(task_id)
            await handle.cancel()
            return True
        except Exception as e:
            logger.error(f"Failed to cancel Temporal workflow {task_id}: {e}")
            return False

    async def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get Temporal workflow status."""
        try:
            handle = self.client.get_workflow_handle(task_id)
            description = await handle.describe()

            status_map = {
                "RUNNING": "working",
                "COMPLETED": "completed",
                "FAILED": "failed",
                "CANCELLED": "canceled",
                "TERMINATED": "canceled",
            }

            return {
                "state": status_map.get(description.status.name, "unknown"),
            }
        except Exception as e:
            logger.error(f"Failed to get Temporal workflow status {task_id}: {e}")
            return None


# Temporal workflow definition
# This needs to be defined separately and registered with a Temporal Worker


class A2AWorkflow:
    """Temporal workflow for A2A task execution.

    Usage:
        ```python
        from temporalio import workflow
        from temporalio.worker import Worker

        @workflow.defn(name="A2AWorkflow")
        class MyA2AWorkflow(A2AWorkflow):
            pass

        # Register with worker
        worker = Worker(
            client,
            task_queue="a2a-tasks",
            workflows=[MyA2AWorkflow],
            activities=[execute_a2a_activity],
        )
        ```
    """

    @staticmethod
    async def run(
        message: Dict[str, Any], handler_module: str, handler_class: str
    ) -> Dict[str, Any]:
        """Execute A2A task within Temporal workflow.

        This is a template - actual implementation requires Temporal's
        workflow context which can only be used inside a workflow function.
        """
        from temporalio import workflow

        # Call activity to execute task
        return await workflow.execute_activity(
            "execute_a2a_activity",
            args=(message, handler_module, handler_class),
            start_to_close_timeout=workflow.timedelta(minutes=30),
        )


async def execute_a2a_activity(
    message: Dict[str, Any], handler_module: str, handler_class: str
) -> Dict[str, Any]:
    """Temporal activity to execute A2A task.

    This function should be registered as a Temporal activity.
    """
    import importlib

    # Import handler class
    module = importlib.import_module(handler_module)
    HandlerClass = getattr(module, handler_class)
    handler = HandlerClass()

    try:
        # Execute task
        if hasattr(handler, "execute"):
            result = handler.execute(message)
        else:
            result = handler(message)

        return {"state": "completed", "result": result}
    except Exception as e:
        logger.exception("Temporal activity failed")
        return {"state": "failed", "error": str(e)}
