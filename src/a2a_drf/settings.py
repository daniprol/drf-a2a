"""A2A-DRF settings.

Provides settings class and utilities for configuring A2A-DRF.
Allows both programmatic and Django settings.py configuration.

Example:
    # In settings.py
    A2A_DRF = {
        'STORAGE_BACKEND': 'a2a_drf.storage.django:DjangoTaskStorage',
        'QUEUE_BACKEND': 'a2a_drf.queue.redis_streams:RedisEventQueue',
        'TASK_BACKEND': 'a2a_drf.backend.celery:CeleryTaskBackend',
        'STORAGE_KWARGS': {},
        'QUEUE_KWARGS': {'redis_url': 'redis://localhost:6379/0'},
        'TASK_KWARGS': {'celery_app': 'myapp.celery'},
        'EVENT_RETENTION_HOURS': 24,
    }

    # Or use defaults with minimal config
    A2A_DRF = {
        'STORAGE_BACKEND': 'django',
    }
"""

from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Type
from importlib import import_module


@dataclass
class A2ADrfSettings:
    """Settings for A2A-DRF.

    These can be overridden in Django's settings.py under the A2A_DRF key.
    """

    # Backend class paths or shortcut strings
    STORAGE_BACKEND: str = "a2a_drf.storage.in_memory:InMemoryTaskStorage"
    QUEUE_BACKEND: str = "a2a_drf.queue.in_memory:InMemoryEventQueue"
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
        return self._instantiate_backend(self.STORAGE_BACKEND, self.STORAGE_KWARGS)

    def get_queue_backend(self) -> Any:
        """Instantiate and return the configured queue backend."""
        return self._instantiate_backend(self.QUEUE_BACKEND, self.QUEUE_KWARGS)

    def get_task_backend(self, storage: Any) -> Any:
        """Instantiate and return the configured task backend."""
        kwargs = dict(self.TASK_KWARGS)
        if "storage" not in kwargs:
            kwargs["storage"] = storage
        return self._instantiate_backend(self.TASK_BACKEND, kwargs)

    def _instantiate_backend(self, backend_spec: str, kwargs: Dict[str, Any]) -> Any:
        """Instantiate a backend from its module path.

        Args:
            backend_spec: Either a shortcut ('django', 'memory') or
                         module path ('a2a_drf.storage.django:DjangoTaskStorage')
            kwargs: Keyword arguments for backend instantiation

        Returns:
            Instantiated backend instance.
        """
        # Handle shortcut strings
        shortcuts = {
            "django": "a2a_drf.storage.django:DjangoTaskStorage",
            "memory": "a2a_drf.storage.in_memory:InMemoryTaskStorage",
            "redis": "a2a_drf.queue.redis_streams:RedisEventQueue",
            "eventstream": "a2a_drf.queue.django_eventstream:DjangoEventStreamQueue",
            "asyncio": "a2a_drf.backend.asyncio:AsyncioTaskBackend",
            "celery": "a2a_drf.backend.celery:CeleryTaskBackend",
            "temporal": "a2a_drf.backend.temporal:TemporalTaskBackend",
            "memory_queue": "a2a_drf.queue.in_memory:InMemoryQueue",
        }

        if backend_spec in shortcuts:
            backend_spec = shortcuts[backend_spec]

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
def load_backend_class(backend_spec: str) -> Type:
    """Load a backend class from its module path.

    Args:
        backend_spec: Module path ('a2a_drf.storage.django:DjangoTaskStorage')

    Returns:
        The backend class.

    Raises:
        ImportError: If the module or class cannot be loaded.
    """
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
]
