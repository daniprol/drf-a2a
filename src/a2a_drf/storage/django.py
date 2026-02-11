"""Django ORM storage backend for A2A-DRF."""

from typing import Any, Dict, List, Optional
from datetime import datetime
from asgiref.sync import sync_to_async

try:
    from django.db import models

    DJANGO_AVAILABLE = True
except ImportError:
    DJANGO_AVAILABLE = False
    models = None

from a2a_drf.storage.base import TaskStorage
from a2a_drf.types import Task, TaskStatus


class A2ATaskModel(models.Model):
    """Django ORM model for storing A2A tasks."""

    task_id = models.CharField(max_length=100, unique=True, db_index=True)
    context_id = models.CharField(max_length=100, null=True, blank=True, db_index=True)
    status = models.CharField(max_length=50, db_index=True)
    status_message = models.TextField(null=True, blank=True)
    status_progress = models.IntegerField(null=True, blank=True)
    artifacts = models.JSONField(default=list)
    metadata = models.JSONField(default=dict, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "a2a_drf"
        db_table = "a2a_drf_tasks"
        indexes = [
            models.Index(fields=["context_id", "created_at"]),
        ]

    def to_task(self) -> Task:
        """Convert model instance to Task dataclass."""
        return Task(
            id=self.task_id,
            status=TaskStatus(
                state=self.status,
                message=self.status_message,
                progress=self.status_progress,
            ),
            artifacts=self.artifacts,
            context_id=self.context_id,
            metadata=self.metadata,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_task(cls, task: Task) -> "A2ATaskModel":
        """Create model instance from Task dataclass."""
        return cls(
            task_id=task.id,
            context_id=task.context_id,
            status=task.status.state,
            status_message=task.status.message,
            status_progress=task.status.progress,
            artifacts=task.artifacts or [],
            metadata=task.metadata or {},
        )


class DjangoTaskStorage(TaskStorage):
    """Django ORM-based task storage (alias for consistency)."""

    def __init__(self, model_class=None):
        if not DJANGO_AVAILABLE:
            raise ImportError("Django is required for DjangoTaskStorage")
        self.model_class = model_class or A2ATaskModel

    @sync_to_async
    def save_task(self, task: Task) -> None:
        """Save or update task."""
        defaults = {
            "context_id": task.context_id,
            "status": task.status.state,
            "status_message": task.status.message,
            "status_progress": task.status.progress,
            "artifacts": task.artifacts or [],
            "metadata": task.metadata or {},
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
    def list_tasks(self, context_id: Optional[str] = None) -> List[Task]:
        """List tasks, optionally filtered by context."""
        queryset = self.model_class.objects.all()
        if context_id:
            queryset = queryset.filter(context_id=context_id)

        return [obj.to_task() for obj in queryset.order_by("-created_at")]

    @sync_to_async
    def delete_task(self, task_id: str) -> None:
        """Delete task."""
        self.model_class.objects.filter(task_id=task_id).delete()


# Backward compatibility alias
DjangoStorage = DjangoTaskStorage
