"""Push notification orchestration for A2A-DRF."""

from __future__ import annotations

import logging
from urllib.parse import urlsplit

from a2a.types import AgentCard, PushNotificationConfig, Task, TaskPushNotificationConfig

from a2a_drf.notifications.sender.base import PushNotificationSender
from a2a_drf.notifications.store.base import PushNotificationConfigStore

logger = logging.getLogger(__name__)


class PushNotificationError(Exception):
    """Base class for push notification errors."""


class PushNotificationNotSupportedError(PushNotificationError):
    """Raised when push notifications are not supported by agent capability."""


class PushNotificationUnsupportedOperationError(PushNotificationError):
    """Raised when push notification operation is not configured."""


class PushNotificationConfigNotFoundError(PushNotificationError):
    """Raised when a requested push notification config does not exist."""


class PushNotificationValidationError(PushNotificationError):
    """Raised when push configuration input is invalid."""


class PushNotificationService:
    """Service handling config CRUD and callback dispatch."""

    def __init__(
        self,
        storage,
        config_store: PushNotificationConfigStore | None = None,
        sender: PushNotificationSender | None = None,
        enabled: bool = True,
        allow_insecure_urls: bool = False,
    ) -> None:
        self.storage = storage
        self.config_store = config_store
        self.sender = sender
        self.enabled = enabled
        self.allow_insecure_urls = allow_insecure_urls

    async def ensure_push_supported(self, agent_card: AgentCard | None = None) -> None:
        """Ensure push notifications are available for request-time operations."""
        if not self.enabled:
            raise PushNotificationUnsupportedOperationError(
                "Push notification operations are disabled by server settings"
            )

        supports_push = bool(
            agent_card and agent_card.capabilities and agent_card.capabilities.push_notifications
        )
        if not supports_push:
            raise PushNotificationNotSupportedError("Push notifications are not supported by this agent")

        if self.config_store is None:
            raise PushNotificationUnsupportedOperationError(
                "Push notification config store is not configured"
            )

    async def set_task_push_notification_config(
        self,
        params: TaskPushNotificationConfig,
        agent_card: AgentCard | None = None,
    ) -> TaskPushNotificationConfig:
        """Set/update callback config for a task."""
        validated = await self.validate_task_push_notification_config(params, agent_card=agent_card)
        await self._require_task(validated.task_id)
        await self.config_store.set_info(
            validated.task_id,
            validated.push_notification_config,
        )
        return validated

    async def validate_task_push_notification_config(
        self,
        params: TaskPushNotificationConfig,
        agent_card: AgentCard | None = None,
    ) -> TaskPushNotificationConfig:
        """Validate push config semantics independent of task persistence checks."""
        await self.ensure_push_supported(agent_card)
        config = params.push_notification_config.model_copy(deep=True)
        if not config.id:
            config.id = params.task_id
        self._validate_notification_url(config)
        return TaskPushNotificationConfig(task_id=params.task_id, push_notification_config=config)

    async def get_task_push_notification_config(
        self,
        task_id: str,
        config_id: str | None = None,
        agent_card: AgentCard | None = None,
    ) -> TaskPushNotificationConfig:
        """Get one callback config for a task."""
        await self.ensure_push_supported(agent_card)
        await self._require_task(task_id)

        configs = await self.config_store.get_info(task_id)
        if not configs:
            raise PushNotificationConfigNotFoundError(
                f"Push notification config for task {task_id} not found"
            )

        selected = None
        if config_id is not None:
            for config in configs:
                if config.id == config_id:
                    selected = config
                    break
        else:
            for config in configs:
                if config.id == task_id:
                    selected = config
                    break
            if selected is None:
                selected = configs[0]

        if selected is None:
            raise PushNotificationConfigNotFoundError(
                f"Push notification config '{config_id}' for task {task_id} not found"
            )

        return TaskPushNotificationConfig(task_id=task_id, push_notification_config=selected)

    async def list_task_push_notification_configs(
        self,
        task_id: str,
        agent_card: AgentCard | None = None,
    ) -> list[TaskPushNotificationConfig]:
        """List callback configs for a task."""
        await self.ensure_push_supported(agent_card)
        await self._require_task(task_id)

        configs = await self.config_store.get_info(task_id)
        return [
            TaskPushNotificationConfig(task_id=task_id, push_notification_config=config)
            for config in configs
        ]

    async def delete_task_push_notification_config(
        self,
        task_id: str,
        config_id: str,
        agent_card: AgentCard | None = None,
    ) -> None:
        """Delete one callback config for a task."""
        await self.ensure_push_supported(agent_card)
        await self._require_task(task_id)
        await self.config_store.delete_info(task_id, config_id)

    async def register_from_send_configuration(
        self,
        task_id: str,
        raw_params: dict,
        agent_card: AgentCard | None = None,
    ) -> None:
        """Persist inline push config passed in `tasks/send` request configuration."""
        if not isinstance(raw_params, dict):
            return

        configuration = raw_params.get("configuration")
        if not isinstance(configuration, dict):
            return

        raw_push_config = configuration.get("pushNotificationConfig")
        if raw_push_config is None:
            raw_push_config = configuration.get("push_notification_config")

        if raw_push_config is None:
            return

        if not isinstance(raw_push_config, dict):
            raise PushNotificationValidationError("configuration.pushNotificationConfig must be an object")

        config = PushNotificationConfig.model_validate(raw_push_config)
        await self.set_task_push_notification_config(
            TaskPushNotificationConfig(task_id=task_id, push_notification_config=config),
            agent_card=agent_card,
        )

    async def send_task_notification(self, task: Task) -> None:
        """Send callback notifications for a task if configured."""
        if not self.enabled or self.config_store is None or self.sender is None:
            return

        try:
            await self.sender.send_notification(task)
        except Exception:
            logger.exception("Failed sending push notification callbacks for task %s", task.id)

    async def _require_task(self, task_id: str) -> None:
        task = await self.storage.get_task(task_id)
        if task is None:
            raise LookupError(f"Task {task_id} not found")

    def _validate_notification_url(self, config: PushNotificationConfig) -> None:
        parsed = urlsplit(config.url)
        if parsed.scheme not in {"http", "https"}:
            raise PushNotificationValidationError(
                "Push notification URL must use http:// or https://"
            )

        if parsed.scheme == "http" and not self.allow_insecure_urls:
            raise PushNotificationValidationError(
                "Push notification URL must use https:// unless ALLOW_INSECURE_NOTIFICATION_URLS is true"
            )

        if not parsed.netloc:
            raise PushNotificationValidationError("Push notification URL must include a valid host")
