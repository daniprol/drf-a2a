"""Django ORM-backed push notification config store."""

from __future__ import annotations

from asgiref.sync import sync_to_async

try:
    from django.db import models

    DJANGO_AVAILABLE = True
except ImportError:  # pragma: no cover - optional runtime dependency
    DJANGO_AVAILABLE = False
    models = None  # type: ignore

from a2a.types import PushNotificationAuthenticationInfo, PushNotificationConfig

from a2a_drf.notifications.store.base import PushNotificationConfigStore


class A2ATaskPushNotificationConfigModel(models.Model):
    """Persisted push notification configuration for an A2A task."""

    task_id = models.CharField(max_length=255, db_index=True)
    config_id = models.CharField(max_length=255, db_index=True)

    url = models.URLField(max_length=2048)
    token = models.CharField(max_length=1024, null=True, blank=True)
    authentication = models.JSONField(default=dict, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "a2a_drf"
        db_table = "a2a_drf_task_push_notification_configs"
        ordering = ["created_at"]
        unique_together = [["task_id", "config_id"]]
        indexes = [
            models.Index(fields=["task_id", "created_at"]),
            models.Index(fields=["task_id", "config_id"]),
        ]

    def to_push_notification_config(self) -> PushNotificationConfig:
        """Convert ORM row to A2A PushNotificationConfig model."""
        auth = None
        if self.authentication:
            auth = PushNotificationAuthenticationInfo.model_validate(self.authentication)

        return PushNotificationConfig(
            id=self.config_id,
            url=self.url,
            token=self.token,
            authentication=auth,
        )


class DjangoPushNotificationConfigStore(PushNotificationConfigStore):
    """Push notification config store backed by Django ORM."""

    def __init__(self, model_class=None):
        if not DJANGO_AVAILABLE:
            raise ImportError(
                "Django is required for DjangoPushNotificationConfigStore. "
                "Install with: pip install django"
            )
        self.model_class = model_class or A2ATaskPushNotificationConfigModel

    @sync_to_async
    def set_info(self, task_id: str, notification_config: PushNotificationConfig) -> None:
        """Create or update a config entry by `(task_id, config_id)`."""
        config_id = notification_config.id or task_id

        auth_payload = None
        if notification_config.authentication is not None:
            auth_payload = notification_config.authentication.model_dump(by_alias=True, mode="json")

        self.model_class.objects.update_or_create(
            task_id=task_id,
            config_id=config_id,
            defaults={
                "url": notification_config.url,
                "token": notification_config.token,
                "authentication": auth_payload,
            },
        )

    @sync_to_async
    def get_info(self, task_id: str) -> list[PushNotificationConfig]:
        """List all configs for a task."""
        queryset = self.model_class.objects.filter(task_id=task_id).order_by("created_at")
        return [obj.to_push_notification_config() for obj in queryset]

    @sync_to_async
    def delete_info(self, task_id: str, config_id: str | None = None) -> None:
        """Delete one or all config entries for a task."""
        queryset = self.model_class.objects.filter(task_id=task_id)
        if config_id is not None:
            queryset = queryset.filter(config_id=config_id)
        queryset.delete()
