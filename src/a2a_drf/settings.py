"""A2A-DRF settings and backend loader utilities."""

from dataclasses import dataclass, field
from importlib import import_module
from typing import Any, Literal

BackendKind = Literal[
    "storage",
    "queue",
    "task",
    "notification_store",
    "notification_sender",
    "registry_storage",
    "registry_vector",
    "registry_embedding",
]

STORAGE_BACKEND_SHORTCUTS: dict[str, str] = {
    "django": "a2a_drf.storage.django:DjangoTaskStorage",
    "memory": "a2a_drf.storage.in_memory:InMemoryTaskStorage",
}

QUEUE_BACKEND_SHORTCUTS: dict[str, str] = {
    "memory": "a2a_drf.queue.in_memory:InMemoryQueue",
    "memory_queue": "a2a_drf.queue.in_memory:InMemoryQueue",
    "redis": "a2a_drf.queue.redis_streams:RedisEventQueue",
    "eventstream": "a2a_drf.queue.django_eventstream:DjangoEventStreamQueue",
}

TASK_BACKEND_SHORTCUTS: dict[str, str] = {
    "asyncio": "a2a_drf.backend.asyncio:AsyncioTaskBackend",
    "celery": "a2a_drf.backend.celery:CeleryTaskBackend",
    "temporal": "a2a_drf.backend.temporal:TemporalTaskBackend",
}

NOTIFICATION_STORE_BACKEND_SHORTCUTS: dict[str, str] = {
    "notification_memory": "a2a_drf.notifications.store.in_memory:InMemoryPushNotificationConfigStore",
    "notification_django": "a2a_drf.notifications.store.django:DjangoPushNotificationConfigStore",
}

NOTIFICATION_SENDER_BACKEND_SHORTCUTS: dict[str, str] = {
    "notification_httpx": "a2a_drf.notifications.sender.httpx_async:HTTPXPushNotificationSender",
    "notification_celery": "a2a_drf.notifications.sender.celery:CeleryPushNotificationSender",
}

REGISTRY_STORAGE_BACKEND_SHORTCUTS: dict[str, str] = {
    "registry_memory": "a2a_drf.registry.storage.in_memory:InMemoryRegistryStorage",
    "registry_django": "a2a_drf.registry.storage.django:DjangoRegistryStorage",
}

REGISTRY_VECTOR_BACKEND_SHORTCUTS: dict[str, str] = {
    "vector_memory": "a2a_drf.registry.vector.in_memory:InMemoryVectorIndex",
    "faiss": "a2a_drf.registry.vector.faiss:FaissVectorIndex",
    "pgvector": "a2a_drf.registry.vector.pgvector:PgVectorIndex",
}

REGISTRY_EMBEDDING_BACKEND_SHORTCUTS: dict[str, str] = {
    "azure_openai": "a2a_drf.registry.embeddings.azure_openai:AzureOpenAIEmbeddingBackend",
}

ALL_BACKEND_SHORTCUTS: dict[str, str] = {
    **TASK_BACKEND_SHORTCUTS,
    **QUEUE_BACKEND_SHORTCUTS,
    **STORAGE_BACKEND_SHORTCUTS,
    **NOTIFICATION_STORE_BACKEND_SHORTCUTS,
    **NOTIFICATION_SENDER_BACKEND_SHORTCUTS,
    **REGISTRY_STORAGE_BACKEND_SHORTCUTS,
    **REGISTRY_VECTOR_BACKEND_SHORTCUTS,
    **REGISTRY_EMBEDDING_BACKEND_SHORTCUTS,
}


def resolve_backend_spec(backend_spec: str, kind: BackendKind | None = None) -> str:
    """Resolve a shortcut backend spec to a full `module:Class` path."""
    if ":" in backend_spec:
        return backend_spec

    if kind == "storage":
        return STORAGE_BACKEND_SHORTCUTS.get(backend_spec, backend_spec)
    if kind == "queue":
        return QUEUE_BACKEND_SHORTCUTS.get(backend_spec, backend_spec)
    if kind == "task":
        return TASK_BACKEND_SHORTCUTS.get(backend_spec, backend_spec)
    if kind == "notification_store":
        return NOTIFICATION_STORE_BACKEND_SHORTCUTS.get(backend_spec, backend_spec)
    if kind == "notification_sender":
        return NOTIFICATION_SENDER_BACKEND_SHORTCUTS.get(backend_spec, backend_spec)
    if kind == "registry_storage":
        return REGISTRY_STORAGE_BACKEND_SHORTCUTS.get(backend_spec, backend_spec)
    if kind == "registry_vector":
        return REGISTRY_VECTOR_BACKEND_SHORTCUTS.get(backend_spec, backend_spec)
    if kind == "registry_embedding":
        return REGISTRY_EMBEDDING_BACKEND_SHORTCUTS.get(backend_spec, backend_spec)

    return ALL_BACKEND_SHORTCUTS.get(backend_spec, backend_spec)


@dataclass
class A2ADrfSettings:
    """Settings for A2A-DRF.

    These can be overridden in Django's settings.py under the A2A_DRF key.
    """

    # Backend class paths or shortcut strings
    STORAGE_BACKEND: str = "a2a_drf.storage.in_memory:InMemoryTaskStorage"
    QUEUE_BACKEND: str = "a2a_drf.queue.in_memory:InMemoryQueue"
    TASK_BACKEND: str = "a2a_drf.backend.asyncio:AsyncioTaskBackend"

    # Keyword arguments for backend instantiation
    STORAGE_KWARGS: dict[str, Any] = field(default_factory=dict)
    QUEUE_KWARGS: dict[str, Any] = field(default_factory=dict)
    TASK_KWARGS: dict[str, Any] = field(default_factory=dict)

    # Event settings
    EVENT_RETENTION_HOURS: int = 24
    SSE_HEARTBEAT_INTERVAL: int = 15

    # Auth settings
    AUTH_INFER_FROM_CARD: bool = True

    # Push notification settings
    PUSH_NOTIFICATIONS_ENABLED: bool | None = None
    ALLOW_INSECURE_NOTIFICATION_URLS: bool = False
    NOTIFICATION_CONFIG_STORE: str | None = (
        "a2a_drf.notifications.store.in_memory:InMemoryPushNotificationConfigStore"
    )
    NOTIFICATION_SENDER: str | None = None
    NOTIFICATION_CONFIG_STORE_KWARGS: dict[str, Any] = field(default_factory=dict)
    NOTIFICATION_SENDER_KWARGS: dict[str, Any] = field(default_factory=dict)
    NOTIFICATION_HTTP_TIMEOUT_SECONDS: float = 10.0
    NOTIFICATION_MAX_RETRIES: int = 3
    NOTIFICATION_RETRY_BACKOFF_SECONDS: float = 0.5

    # Registry settings
    REGISTRY_ENABLED: bool = False
    REGISTRY_STORAGE_BACKEND: str = (
        "a2a_drf.registry.storage.in_memory:InMemoryRegistryStorage"
    )
    REGISTRY_STORAGE_KWARGS: dict[str, Any] = field(default_factory=dict)
    REGISTRY_VECTOR_BACKEND: str | None = None
    REGISTRY_VECTOR_KWARGS: dict[str, Any] = field(default_factory=dict)
    REGISTRY_EMBEDDING_BACKEND: str | None = None
    REGISTRY_EMBEDDING_KWARGS: dict[str, Any] = field(default_factory=dict)
    REGISTRY_GATEWAY_ENABLED: bool = False
    REGISTRY_GATEWAY_TIMEOUT_SECONDS: float = 30.0
    REGISTRY_PUBLIC_BASE_URL: str | None = None
    REGISTRY_DEFAULT_VISIBILITY: str = "private"
    REGISTRY_TEAM_CLAIM_RESOLVER: str | None = None
    REGISTRY_MAX_CARD_BYTES: int = 1_000_000
    REGISTRY_ALLOWED_SCHEMES: list[str] = field(default_factory=lambda: ["https"])
    REGISTRY_ALLOW_INSECURE_LOCALHOST: bool = True
    REGISTRY_SEARCH_LEXICAL_WEIGHT: float = 0.7
    REGISTRY_SEARCH_VECTOR_WEIGHT: float = 0.3

    def get_storage_backend(self) -> Any:
        """Instantiate and return the configured storage backend."""
        backend_spec = resolve_backend_spec(self.STORAGE_BACKEND, kind="storage")
        return self._instantiate_backend(backend_spec, self.STORAGE_KWARGS)

    def get_queue_backend(self) -> Any:
        """Instantiate and return the configured queue backend."""
        backend_spec = resolve_backend_spec(self.QUEUE_BACKEND, kind="queue")
        return self._instantiate_backend(backend_spec, self.QUEUE_KWARGS)

    def get_task_backend(self, storage: Any, queue: Any = None) -> Any:
        """Instantiate and return the configured task backend.

        Passes `storage` by default and `queue` if the backend supports it.
        """
        kwargs = dict(self.TASK_KWARGS)
        if "storage" not in kwargs:
            kwargs["storage"] = storage
        if queue is not None and "queue" not in kwargs:
            kwargs["queue"] = queue

        backend_spec = resolve_backend_spec(self.TASK_BACKEND, kind="task")
        try:
            return self._instantiate_backend(backend_spec, kwargs)
        except ImportError as e:
            # Backward-compat: not all custom task backends accept `queue`.
            if "unexpected keyword argument 'queue'" in str(e):
                kwargs.pop("queue", None)
                return self._instantiate_backend(backend_spec, kwargs)
            raise

    def get_notification_config_store(self) -> Any:
        """Instantiate and return the configured push notification config store."""
        if not self.NOTIFICATION_CONFIG_STORE:
            return None

        backend_spec = resolve_backend_spec(
            self.NOTIFICATION_CONFIG_STORE,
            kind="notification_store",
        )
        return self._instantiate_backend(backend_spec, self.NOTIFICATION_CONFIG_STORE_KWARGS)

    def get_notification_sender(self, config_store: Any) -> Any:
        """Instantiate and return the configured push notification sender."""
        if not self.NOTIFICATION_SENDER:
            return None

        kwargs = dict(self.NOTIFICATION_SENDER_KWARGS)
        if "config_store" not in kwargs:
            kwargs["config_store"] = config_store
        if "timeout_seconds" not in kwargs:
            kwargs["timeout_seconds"] = self.NOTIFICATION_HTTP_TIMEOUT_SECONDS
        if "max_retries" not in kwargs:
            kwargs["max_retries"] = self.NOTIFICATION_MAX_RETRIES

        backend_spec = resolve_backend_spec(
            self.NOTIFICATION_SENDER,
            kind="notification_sender",
        )
        return self._instantiate_backend(backend_spec, kwargs)

    def get_registry_storage_backend(self) -> Any:
        """Instantiate and return registry storage backend."""
        backend_spec = resolve_backend_spec(
            self.REGISTRY_STORAGE_BACKEND,
            kind="registry_storage",
        )
        return self._instantiate_backend(backend_spec, self.REGISTRY_STORAGE_KWARGS)

    def get_registry_vector_backend(self) -> Any:
        """Instantiate and return optional registry vector backend."""
        if not self.REGISTRY_VECTOR_BACKEND:
            return None
        backend_spec = resolve_backend_spec(
            self.REGISTRY_VECTOR_BACKEND,
            kind="registry_vector",
        )
        return self._instantiate_backend(backend_spec, self.REGISTRY_VECTOR_KWARGS)

    def get_registry_embedding_backend(self) -> Any:
        """Instantiate and return optional registry embedding backend."""
        if not self.REGISTRY_EMBEDDING_BACKEND:
            return None
        backend_spec = resolve_backend_spec(
            self.REGISTRY_EMBEDDING_BACKEND,
            kind="registry_embedding",
        )
        return self._instantiate_backend(backend_spec, self.REGISTRY_EMBEDDING_KWARGS)

    def _instantiate_backend(self, backend_spec: str, kwargs: dict[str, Any]) -> Any:
        """Instantiate a backend from its module path.

        Args:
            backend_spec: Either a shortcut ('django', 'memory') or
                         module path ('a2a_drf.storage.django:DjangoTaskStorage')
            kwargs: Keyword arguments for backend instantiation

        Returns:
            Instantiated backend instance.
        """
        # Parse module path
        if ":" not in backend_spec:
            raise ValueError(
                f"Invalid backend spec '{backend_spec}'. "
                f"Use format 'module:ClassName' or a shortcut like 'django', 'memory'."
            )

        module_path, class_name = backend_spec.split(":", 1)

        # Import and instantiate
        try:
            module = import_module(module_path)
            cls = getattr(module, class_name)
            return cls(**kwargs)
        except ImportError as e:
            raise ImportError(
                f"Failed to import backend '{backend_spec}': {e}. "
                f"Make sure the required package is installed."
            ) from e
        except AttributeError as e:
            raise ImportError(
                f"Backend class '{class_name}' not found in module '{module_path}': {e}"
            ) from e
        except TypeError as e:
            raise ImportError(
                f"Failed to instantiate backend '{backend_spec}' with kwargs {kwargs}: {e}"
            ) from e


def get_a2a_settings() -> A2ADrfSettings:
    """Get A2A-DRF settings from Django configuration.

    Returns:
        A2ADrfSettings instance with user overrides applied.
    """
    from django.conf import settings

    user_settings = getattr(settings, "A2A_DRF", {})

    # Ensure we have a dict-like object
    if user_settings is None:
        user_settings = {}

    return A2ADrfSettings(**user_settings)


# Convenience function for lazy loading in factories
def load_backend_class(backend_spec: str, kind: BackendKind | None = None) -> type:
    """Load a backend class from its module path.

    Args:
        backend_spec: Module path ('a2a_drf.storage.django:DjangoTaskStorage')
            or a configured shortcut (e.g. `memory`, `redis`, `asyncio`).
        kind: Optional backend kind to disambiguate shortcut resolution.

    Returns:
        The backend class.

    Raises:
        ImportError: If the module or class cannot be loaded.
    """
    backend_spec = resolve_backend_spec(backend_spec, kind=kind)

    if ":" not in backend_spec:
        raise ValueError(f"Invalid backend spec '{backend_spec}'. Use format 'module:ClassName'.")

    module_path, class_name = backend_spec.split(":", 1)

    try:
        module = import_module(module_path)
        return getattr(module, class_name)
    except ImportError as e:
        raise ImportError(
            f"Failed to import '{backend_spec}': {e}. "
            f"Is the required extra installed? (e.g., pip install a2a-drf[celery])"
        ) from e
    except AttributeError as e:
        raise ImportError(f"Class '{class_name}' not found in '{module_path}': {e}") from e


__all__ = [
    "A2ADrfSettings",
    "get_a2a_settings",
    "load_backend_class",
    "resolve_backend_spec",
]
