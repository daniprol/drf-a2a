"""A2A-DRF settings and backend loader utilities."""

from dataclasses import dataclass, field
from importlib import import_module
from typing import Any, Dict, Literal, Optional, Type

BackendKind = Literal["storage", "queue", "task"]

STORAGE_BACKEND_SHORTCUTS: Dict[str, str] = {
    "django": "a2a_drf.storage.django:DjangoTaskStorage",
    "memory": "a2a_drf.storage.in_memory:InMemoryTaskStorage",
}

QUEUE_BACKEND_SHORTCUTS: Dict[str, str] = {
    "memory": "a2a_drf.queue.in_memory:InMemoryQueue",
    "memory_queue": "a2a_drf.queue.in_memory:InMemoryQueue",
    "redis": "a2a_drf.queue.redis_streams:RedisEventQueue",
    "eventstream": "a2a_drf.queue.django_eventstream:DjangoEventStreamQueue",
}

TASK_BACKEND_SHORTCUTS: Dict[str, str] = {
    "asyncio": "a2a_drf.backend.asyncio:AsyncioTaskBackend",
    "celery": "a2a_drf.backend.celery:CeleryTaskBackend",
    "temporal": "a2a_drf.backend.temporal:TemporalTaskBackend",
}

ALL_BACKEND_SHORTCUTS: Dict[str, str] = {
    **TASK_BACKEND_SHORTCUTS,
    **QUEUE_BACKEND_SHORTCUTS,
    **STORAGE_BACKEND_SHORTCUTS,
}


def resolve_backend_spec(backend_spec: str, kind: Optional[BackendKind] = None) -> str:
    """Resolve a shortcut backend spec to a full `module:Class` path."""
    if ":" in backend_spec:
        return backend_spec

    if kind == "storage":
        return STORAGE_BACKEND_SHORTCUTS.get(backend_spec, backend_spec)
    if kind == "queue":
        return QUEUE_BACKEND_SHORTCUTS.get(backend_spec, backend_spec)
    if kind == "task":
        return TASK_BACKEND_SHORTCUTS.get(backend_spec, backend_spec)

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
    STORAGE_KWARGS: Dict[str, Any] = field(default_factory=dict)
    QUEUE_KWARGS: Dict[str, Any] = field(default_factory=dict)
    TASK_KWARGS: Dict[str, Any] = field(default_factory=dict)

    # Event settings
    EVENT_RETENTION_HOURS: int = 24
    SSE_HEARTBEAT_INTERVAL: int = 15

    # Auth settings
    AUTH_INFER_FROM_CARD: bool = True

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

    def _instantiate_backend(self, backend_spec: str, kwargs: Dict[str, Any]) -> Any:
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
def load_backend_class(backend_spec: str, kind: Optional[BackendKind] = None) -> Type:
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
