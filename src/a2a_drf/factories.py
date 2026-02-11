"""Factory function for creating A2A viewsets.

Provides lazy loading of backends to avoid import errors when packages aren't installed.

Example:
    # Simple usage - uses defaults from settings
    from a2a_drf import create_a2a_viewset

    TravelViewSet = create_a2a_viewset(
        agent_card=agent_card,
        agent_executor=TravelExecutor(),
    )

    # Override with settings.py
    A2A_DRF = {
        'STORAGE_BACKEND': 'django',
        'QUEUE_BACKEND': 'redis',
        'QUEUE_KWARGS': {'redis_url': 'redis://localhost:6379/0'},
    }
"""

from typing import Any


def create_a2a_viewset(
    agent_card: Any,
    agent_executor: Any,
    storage: str | type[Any] | None = None,
    queue: str | type[Any] | None = None,
    backend: str | type[Any] | None = None,
    notification_store: str | type[Any] | None = None,
    notification_sender: str | type[Any] | None = None,
    storage_kwargs: dict[str, Any] | None = None,
    queue_kwargs: dict[str, Any] | None = None,
    backend_kwargs: dict[str, Any] | None = None,
    notification_store_kwargs: dict[str, Any] | None = None,
    notification_sender_kwargs: dict[str, Any] | None = None,
    authentication_classes: list[type[Any]] | None = None,
    permission_classes: list[type[Any]] | None = None,
    throttle_classes: list[type[Any]] | None = None,
    # Deprecated aliases kept for backward-compatibility.
    authentication: str | list[type[Any]] | None = "infer",
    permissions: list[type[Any]] | None = None,
    throttling: list[type[Any]] | None = None,
) -> type[Any]:
    """Create a configured A2A ViewSet.

    This factory creates a fully configured A2A ViewSet with lazy loading
    of backends to avoid import errors for optional dependencies.

    Args:
        agent_card: AgentCard instance from a2a-sdk.
        agent_executor: Agent executor instance with execute() method.
        storage: Storage backend dotted path or None to use settings.
                Examples: 'django', 'a2a_drf.storage.django:DjangoTaskStorage'
        queue: Queue backend dotted path or None to use settings.
        backend: Task backend dotted path or None to use settings.
        storage_kwargs: Keyword arguments for storage instantiation.
        queue_kwargs: Keyword arguments for queue instantiation.
        backend_kwargs: Keyword arguments for backend instantiation.
        authentication_classes: DRF authentication classes.
        permission_classes: DRF permission classes.
        throttle_classes: DRF throttle classes.
        authentication: Deprecated alias; "infer", list of auth classes, or None.
        permissions: Deprecated alias for `permission_classes`.
        throttling: Deprecated alias for `throttle_classes`.

    Returns:
        Configured A2A ViewSet class.
    """
    from a2a_drf.auth import infer_authentication_from_card
    from a2a_drf.notifications.service import PushNotificationService
    from a2a_drf.settings import get_a2a_settings, load_backend_class
    from a2a_drf.viewsets import A2AViewSet

    # Get settings for defaults
    settings = get_a2a_settings()

    # Determine authentication classes
    if authentication_classes is not None:
        auth_classes = authentication_classes
    elif isinstance(authentication, list):
        auth_classes = authentication
    elif authentication == "infer":
        auth_classes = infer_authentication_from_card(agent_card)
    else:
        auth_classes = []

    # Instantiate storage
    if storage is None:
        storage_instance = settings.get_storage_backend()
    elif isinstance(storage, str):
        storage_kwargs = storage_kwargs or {}
        storage_cls = load_backend_class(storage, kind="storage")
        storage_instance = storage_cls(**storage_kwargs)
    else:
        storage_kwargs = storage_kwargs or {}
        storage_instance = storage(**storage_kwargs) if isinstance(storage, type) else storage

    # Instantiate queue
    if queue is None:
        queue_instance = settings.get_queue_backend()
    elif isinstance(queue, str):
        queue_kwargs = queue_kwargs or {}
        queue_cls = load_backend_class(queue, kind="queue")
        queue_instance = queue_cls(**queue_kwargs)
    else:
        queue_kwargs = queue_kwargs or {}
        queue_instance = queue(**queue_kwargs) if isinstance(queue, type) else queue

    # Instantiate backend
    if backend is None:
        backend_instance = settings.get_task_backend(storage_instance, queue_instance)
    elif isinstance(backend, str):
        backend_kwargs = dict(backend_kwargs or {})
        if "storage" not in backend_kwargs:
            backend_kwargs["storage"] = storage_instance
        if "queue" not in backend_kwargs:
            backend_kwargs["queue"] = queue_instance
        backend_cls = load_backend_class(backend, kind="task")
        try:
            backend_instance = backend_cls(**backend_kwargs)
        except TypeError:
            backend_kwargs.pop("queue", None)
            backend_instance = backend_cls(**backend_kwargs)
    else:
        backend_kwargs = dict(backend_kwargs or {})
        if isinstance(backend, type):
            if "storage" not in backend_kwargs:
                backend_kwargs["storage"] = storage_instance
            if "queue" not in backend_kwargs:
                backend_kwargs["queue"] = queue_instance
            try:
                backend_instance = backend(**backend_kwargs)
            except TypeError:
                backend_kwargs.pop("queue", None)
                backend_instance = backend(**backend_kwargs)
        else:
            backend_instance = backend

    # Instantiate notification config store
    if notification_store is None:
        notification_store_instance = settings.get_notification_config_store()
    elif isinstance(notification_store, str):
        notification_store_kwargs = notification_store_kwargs or {}
        notification_store_cls = load_backend_class(
            notification_store,
            kind="notification_store",
        )
        notification_store_instance = notification_store_cls(**notification_store_kwargs)
    else:
        notification_store_kwargs = notification_store_kwargs or {}
        if isinstance(notification_store, type):
            notification_store_instance = notification_store(**notification_store_kwargs)
        else:
            notification_store_instance = notification_store

    # Instantiate notification sender
    if notification_sender is None:
        notification_sender_instance = settings.get_notification_sender(notification_store_instance)
    elif isinstance(notification_sender, str):
        notification_sender_kwargs = dict(notification_sender_kwargs or {})
        if "config_store" not in notification_sender_kwargs:
            notification_sender_kwargs["config_store"] = notification_store_instance
        notification_sender_cls = load_backend_class(
            notification_sender,
            kind="notification_sender",
        )
        notification_sender_instance = notification_sender_cls(**notification_sender_kwargs)
    else:
        notification_sender_kwargs = dict(notification_sender_kwargs or {})
        if isinstance(notification_sender, type):
            if "config_store" not in notification_sender_kwargs:
                notification_sender_kwargs["config_store"] = notification_store_instance
            notification_sender_instance = notification_sender(**notification_sender_kwargs)
        else:
            notification_sender_instance = notification_sender

    push_enabled = settings.PUSH_NOTIFICATIONS_ENABLED
    if push_enabled is None:
        push_enabled = True

    notification_service_instance = PushNotificationService(
        storage=storage_instance,
        config_store=notification_store_instance,
        sender=notification_sender_instance,
        enabled=push_enabled,
        allow_insecure_urls=settings.ALLOW_INSECURE_NOTIFICATION_URLS,
    )

    # Backends can opt into callback delivery by reading this attribute.
    backend_instance.notification_service = notification_service_instance

    # Create ViewSet class
    _agent_card = agent_card
    _agent_executor = agent_executor() if isinstance(agent_executor, type) else agent_executor
    _auth_classes = auth_classes
    _permissions = permission_classes if permission_classes is not None else (permissions or [])
    _throttling = throttle_classes if throttle_classes is not None else (throttling or [])

    class ConfiguredA2AViewSet(A2AViewSet):
        storage = storage_instance
        queue = queue_instance
        backend = backend_instance
        notification_service = notification_service_instance
        agent_card = _agent_card
        agent_executor = _agent_executor
        authentication_classes = _auth_classes
        permission_classes = _permissions
        throttle_classes = _throttling

    # Set class name
    agent_name = getattr(agent_card, "name", "A2A").replace(" ", "")
    ConfiguredA2AViewSet.__name__ = f"{agent_name}ViewSet"
    ConfiguredA2AViewSet.__qualname__ = f"{agent_name}ViewSet"

    return ConfiguredA2AViewSet


__all__ = ["create_a2a_viewset"]
