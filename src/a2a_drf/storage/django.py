"""Django ORM storage backend for A2A-DRF."""

from typing import Any, Dict, List, Optional
from datetime import datetime
from asgiref.sync import sync_to_async
import json

try:
    from django.db import models

    DJANGO_AVAILABLE = True
except ImportError:
    DJANGO_AVAILABLE = False
    models = None  # type: ignore

from a2a.types import Task, TaskStatus, Artifact
from a2a_drf.storage.base import TaskStorage, EventStorage


class A2ATaskModel(models.Model):
    """Django ORM model for storing A2A tasks.

    This model closely aligns with the a2a-sdk Task type structure.
    """

    task_id = models.CharField(
        max_length=255, unique=True, db_index=True, help_text="Unique task identifier"
    )
    context_id = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        db_index=True,
        help_text="Optional context identifier for grouping tasks",
    )

    # Task status fields
    status_state = models.CharField(
        max_length=50, db_index=True, help_text="Current state of the task"
    )
    status_message = models.JSONField(
        null=True, blank=True, help_text="Status message as JSON (a2a Message type)"
    )
    status_progress = models.FloatField(
        null=True, blank=True, help_text="Progress percentage (0-100)"
    )

    # Task data
    artifacts = models.JSONField(default=list, help_text="List of artifacts produced by the task")
    metadata = models.JSONField(
        default=dict, null=True, blank=True, help_text="Additional task metadata"
    )

    # Session/history - stored as JSON for flexibility
    session_id = models.CharField(
        max_length=255, null=True, blank=True, db_index=True, help_text="Session identifier"
    )
    history = models.JSONField(default=list, help_text="Message history for this task")

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "a2a_drf"
        db_table = "a2a_drf_tasks"
        indexes = [
            models.Index(fields=["context_id", "created_at"]),
            models.Index(fields=["session_id", "created_at"]),
            models.Index(fields=["status_state", "created_at"]),
        ]
        ordering = ["-created_at"]

    def to_task(self) -> Task:
        """Convert model instance to a2a-sdk Task model."""
        task_data = {
            "id": self.task_id,
            "status": {
                "state": self.status_state,
                "message": self.status_message,
            },
            "artifacts": self.artifacts or [],
            "metadata": self.metadata or {},
            "sessionId": self.session_id,
            "history": self.history or [],
        }

        # Only include optional fields if they exist
        if self.status_progress is not None:
            task_data["status"]["progress"] = self.status_progress

        return Task.model_validate(task_data)

    @classmethod
    def from_task(cls, task: Task) -> "A2ATaskModel":
        """Create model instance from a2a-sdk Task model."""
        task_data = task.model_dump(by_alias=True)

        return cls(
            task_id=task.id,
            context_id=task.context_id,
            status_state=task.status.state.value,
            status_message=task_data.get("status", {}).get("message"),
            status_progress=task_data.get("status", {}).get("progress"),
            artifacts=task_data.get("artifacts", []),
            metadata=task_data.get("metadata", {}),
            session_id=task_data.get("sessionId"),
            history=task_data.get("history", []),
        )


class A2AEventModel(models.Model):
    """Django ORM model for storing A2A events.

    Events are stored separately from tasks to allow efficient querying
    and replay of event streams. Uses a ForeignKey-like relationship
    through task_id field for performance (avoids actual FK constraint).
    """

    event_id = models.CharField(
        max_length=255, db_index=True, help_text="Sequential event ID within the task"
    )
    task_id = models.CharField(
        max_length=255,
        db_index=True,
        help_text="Task this event belongs to (not a FK for performance)",
    )
    event_type = models.CharField(
        max_length=50,
        choices=[
            ("status", "Task Status Update"),
            ("artifact", "Task Artifact Update"),
        ],
        help_text="Type of event",
    )

    # Event data stored as JSON
    event_data = models.JSONField(help_text="Full event data as JSON")

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        app_label = "a2a_drf"
        db_table = "a2a_drf_events"
        indexes = [
            models.Index(fields=["task_id", "created_at"]),
            models.Index(fields=["task_id", "event_id"]),
            models.Index(fields=["created_at"]),  # For cleanup queries
        ]
        ordering = ["created_at"]
        # Composite unique constraint
        unique_together = [["task_id", "event_id"]]

    def to_event(self) -> Dict[str, Any]:
        """Convert model instance to event dict."""
        return {
            **self.event_data,
            "_event_id": self.event_id,
            "_timestamp": self.created_at.isoformat(),
        }


class DjangoTaskStorage(TaskStorage):
    """Django ORM-based task storage backend.

    Uses A2ATaskModel for persistence. Supports all a2a-sdk Task features.
    """

    def __init__(self, model_class=None):
        if not DJANGO_AVAILABLE:
            raise ImportError(
                "Django is required for DjangoTaskStorage. Install with: pip install django"
            )
        self.model_class = model_class or A2ATaskModel

    @sync_to_async
    def save_task(self, task: Task) -> None:
        """Save or update task."""
        task_data = task.model_dump(by_alias=True)

        defaults = {
            "context_id": task.context_id,
            "status_state": task.status.state.value,
            "status_message": task_data.get("status", {}).get("message"),
            "status_progress": task_data.get("status", {}).get("progress"),
            "artifacts": task_data.get("artifacts", []),
            "metadata": task_data.get("metadata", {}),
            "session_id": task_data.get("sessionId"),
            "history": task_data.get("history", []),
        }

        self.model_class.objects.update_or_create(task_id=task.id, defaults=defaults)

    @sync_to_async
    def get_task(self, task_id: str) -> Optional[Task]:
        """Get task by ID."""
        try:
            obj = self.model_class.objects.get(task_id=task_id)
            return obj.to_task()
        except self.model_class.DoesNotExist:
            return None

    @sync_to_async
    def update_task_status(self, task_id: str, status: TaskStatus) -> None:
        """Update task status."""
        status_data = status.model_dump(by_alias=True)

        updated = self.model_class.objects.filter(task_id=task_id).update(
            status_state=status.state.value,
            status_message=status_data.get("message"),
            status_progress=status_data.get("progress"),
        )

        if not updated:
            from a2a_drf.exceptions import TaskNotFoundError

            raise TaskNotFoundError(f"Task {task_id} not found")

    @sync_to_async
    def add_artifact(self, task_id: str, artifact: Artifact) -> None:
        """Add artifact to task."""
        from django.db.models import F
        from django.db.models.functions import Concat

        artifact_data = artifact.model_dump(by_alias=True)

        # Use atomic update to append artifact
        obj = self.model_class.objects.filter(task_id=task_id).first()
        if not obj:
            from a2a_drf.exceptions import TaskNotFoundError

            raise TaskNotFoundError(f"Task {task_id} not found")

        artifacts = obj.artifacts or []
        artifacts.append(artifact_data)

        self.model_class.objects.filter(task_id=task_id).update(artifacts=artifacts)

    @sync_to_async
    def list_tasks(
        self, context_id: Optional[str] = None, limit: int = 100, offset: int = 0
    ) -> List[Task]:
        """List tasks, optionally filtered by context."""
        queryset = self.model_class.objects.all()

        if context_id:
            queryset = queryset.filter(context_id=context_id)

        queryset = queryset.order_by("-created_at")[offset : offset + limit]

        return [obj.to_task() for obj in queryset]

    @sync_to_async
    def delete_task(self, task_id: str) -> bool:
        """Delete task."""
        deleted, _ = self.model_class.objects.filter(task_id=task_id).delete()
        return deleted > 0


class DjangoEventStorage(EventStorage):
    """Django ORM-based event storage backend.

    Uses A2AEventModel for persistence. Supports event replay for SSE streams.
    """

    def __init__(self, model_class=None):
        if not DJANGO_AVAILABLE:
            raise ImportError(
                "Django is required for DjangoEventStorage. Install with: pip install django"
            )
        self.model_class = model_class or A2AEventModel

    def _get_next_event_id(self, task_id: str) -> str:
        """Get the next sequential event ID for a task."""
        from django.db.models import Max

        result = self.model_class.objects.filter(task_id=task_id).aggregate(max_id=Max("event_id"))

        max_id = result.get("max_id")
        if max_id is None:
            return "1"

        # Increment the numeric ID
        try:
            next_id = int(max_id) + 1
            return str(next_id)
        except ValueError:
            # Fallback to timestamp-based ID if not numeric
            return str(int(datetime.utcnow().timestamp() * 1000))

    @sync_to_async
    def save_event(self, task_id: str, event: Any) -> str:
        """Save an event."""
        # Convert pydantic model to dict if needed
        if hasattr(event, "model_dump"):
            event_data = event.model_dump(by_alias=True)
        else:
            event_data = dict(event)

        # Determine event type from data
        event_type = "status"  # default
        if "artifact" in event_data or event_data.get("type") == "artifact":
            event_type = "artifact"

        # Get next event ID
        event_id = self._get_next_event_id(task_id)

        # Create event record
        self.model_class.objects.create(
            event_id=event_id, task_id=task_id, event_type=event_type, event_data=event_data
        )

        return event_id

    @sync_to_async
    def get_events_for_task(self, task_id: str, limit: int = 1000) -> List[Dict[str, Any]]:
        """Get all events for a task."""
        events = self.model_class.objects.filter(task_id=task_id).order_by("created_at")[:limit]

        return [event.to_event() for event in events]

    async def get_events_since(self, task_id: str, after_event_id: str, limit: int = 1000):
        """Get all events after a specific event ID."""

        # We need to use sync_to_async for the queryset
        @sync_to_async
        def fetch_events():
            return list(
                self.model_class.objects.filter(
                    task_id=task_id, event_id__gt=after_event_id
                ).order_by("created_at")[:limit]
            )

        events = await fetch_events()
        for event in events:
            yield event.to_event()

    @sync_to_async
    def delete_events_for_task(self, task_id: str) -> int:
        """Delete all events for a task."""
        deleted, _ = self.model_class.objects.filter(task_id=task_id).delete()
        return deleted

    @sync_to_async
    def cleanup_old_events(self, max_age_hours: int = 24) -> int:
        """Delete events older than specified hours."""
        from django.utils import timezone
        from datetime import timedelta

        cutoff_time = timezone.now() - timedelta(hours=max_age_hours)

        deleted, _ = self.model_class.objects.filter(created_at__lt=cutoff_time).delete()

        return deleted


# Backward compatibility alias
DjangoStorage = DjangoTaskStorage
