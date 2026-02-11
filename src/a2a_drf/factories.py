"""Factory functions for creating A2A viewsets and routers.

This module provides convenient factory functions that make it easy
to create configured A2A ViewSets with various backend combinations.

Example:
    ```python
    # Basic setup with Django ORM + In-Memory
    from a2a_drf.factories import create_a2a_viewset

    TravelAgentViewSet = create_a2a_viewset(
        agent_card=travel_agent_card,
        agent_executor=TravelExecutor,
    )

    # Production setup with Celery + Redis
    from a2a_drf.backend.celery import CeleryTaskBackend
    from a2a_drf.storage.django import DjangoTaskStorage
    from a2a_drf.queue.redis_streams import RedisEventQueue

    ProductionViewSet = create_a2a_viewset(
        agent_card=travel_agent_card,
        agent_executor=TravelExecutor,
        storage=DjangoTaskStorage(),
        backend=CeleryTaskBackend(celery_app),
        queue=RedisEventQueue(redis_client),
        authentication_classes=[JWTAuthentication],
        throttle_classes=[A2ARateThrottle],
    )
    ```
"""

from typing import Any, Dict, List, Optional, Type, Union
from rest_framework.authentication import BaseAuthentication
from rest_framework.throttling import BaseThrottle
from rest_framework.permissions import BasePermission

from a2a_drf.viewsets import A2AViewSet
from a2a_drf.storage.django import DjangoTaskStorage
from a2a_drf.queue.in_memory import InMemoryEventQueue
from a2a_drf.backend.base import AsyncioTaskBackend


class A2AViewSetFactory:
    """Factory for creating configured A2A ViewSets.

    Provides a fluent interface for configuring all aspects of an A2A agent:
    - Agent card (capabilities, skills, authentication)
    - Storage backend (Django ORM, Celery, Temporal)
    - Queue backend (In-Memory, Redis, django-eventstream)
    - Task backend (Asyncio, Celery, Temporal)
    - Authentication & authorization
    - Rate limiting
    """

    def __init__(self):
        self._config: Dict[str, Any] = {
            "storage": None,
            "queue": None,
            "backend": None,
            "agent_card": None,
            "agent_executor": None,
            "authentication_classes": [],
            "permission_classes": [],
            "throttle_classes": [],
        }

    def with_agent_card(self, agent_card: Any) -> "A2AViewSetFactory":
        """Set the agent card (capabilities, skills, metadata).

        Args:
            agent_card: AgentCard instance or dict with agent metadata

        Returns:
            Self for method chaining
        """
        self._config["agent_card"] = agent_card
        return self

    def with_executor(self, executor: Any) -> "A2AViewSetFactory":
        """Set the agent executor class or instance.

        Args:
            executor: Agent executor class or instance with execute() method

        Returns:
            Self for method chaining
        """
        # Instantiate if it's a class
        if isinstance(executor, type):
            executor = executor()
        self._config["agent_executor"] = executor
        return self

    def with_storage(self, storage: Any) -> "A2AViewSetFactory":
        """Set the storage backend.

        Args:
            storage: TaskStorage instance

        Returns:
            Self for method chaining
        """
        self._config["storage"] = storage
        return self

    def with_queue(self, queue: Any) -> "A2AViewSetFactory":
        """Set the event queue backend.

        Args:
            queue: EventQueue instance

        Returns:
            Self for method chaining
        """
        self._config["queue"] = queue
        return self

    def with_backend(self, backend: Any) -> "A2AViewSetFactory":
        """Set the task execution backend.

        Args:
            backend: TaskBackend instance

        Returns:
            Self for method chaining
        """
        self._config["backend"] = backend
        return self

    def with_authentication(
        self, auth_classes: List[Type[BaseAuthentication]]
    ) -> "A2AViewSetFactory":
        """Set authentication classes.

        Args:
            auth_classes: List of DRF authentication classes

        Returns:
            Self for method chaining
        """
        self._config["authentication_classes"] = auth_classes
        return self

    def with_permissions(
        self, permission_classes: List[Type[BasePermission]]
    ) -> "A2AViewSetFactory":
        """Set permission classes.

        Args:
            permission_classes: List of DRF permission classes

        Returns:
            Self for method chaining
        """
        self._config["permission_classes"] = permission_classes
        return self

    def with_throttling(self, throttle_classes: List[Type[BaseThrottle]]) -> "A2AViewSetFactory":
        """Set throttle classes.

        Args:
            throttle_classes: List of DRF throttle classes

        Returns:
            Self for method chaining
        """
        self._config["throttle_classes"] = throttle_classes
        return self

    def build(self) -> Type[A2AViewSet]:
        """Build and return the configured ViewSet class.

        Returns:
            Configured A2AViewSet class
        """
        # Set defaults if not provided
        if self._config["storage"] is None:
            self._config["storage"] = DjangoTaskStorage()

        if self._config["queue"] is None:
            self._config["queue"] = InMemoryEventQueue()

        if self._config["backend"] is None:
            self._config["backend"] = AsyncioTaskBackend()

        # Create ViewSet class with configuration
        class ConfiguredA2AViewSet(A2AViewSet):
            """Auto-generated A2A ViewSet."""

            storage = self._config["storage"]
            queue = self._config["queue"]
            backend = self._config["backend"]
            agent_card = self._config["agent_card"]
            agent_executor = self._config["agent_executor"]
            authentication_classes = self._config["authentication_classes"]
            permission_classes = self._config["permission_classes"]
            throttle_classes = self._config["throttle_classes"]

        # Set class name based on agent
        if self._config["agent_card"] and hasattr(self._config["agent_card"], "name"):
            agent_name = self._config["agent_card"].name.replace(" ", "")
            ConfiguredA2AViewSet.__name__ = f"{agent_name}ViewSet"

        return ConfiguredA2AViewSet


def create_a2a_viewset(
    agent_card: Any,
    agent_executor: Any,
    storage: Optional[Any] = None,
    queue: Optional[Any] = None,
    backend: Optional[Any] = None,
    authentication_classes: Optional[List[Type[BaseAuthentication]]] = None,
    permission_classes: Optional[List[Type[BasePermission]]] = None,
    throttle_classes: Optional[List[Type[BaseThrottle]]] = None,
) -> Type[A2AViewSet]:
    """Factory function to create a configured A2A ViewSet.

    This is the simplest way to create an A2A agent endpoint.
    Uses sensible defaults for missing components.

    Args:
        agent_card: Agent capabilities and metadata
        agent_executor: Class or instance that handles task execution
        storage: Task storage backend (default: Django ORM)
        queue: Event queue backend (default: In-Memory)
        backend: Task execution backend (default: Asyncio)
        authentication_classes: DRF authentication classes
        permission_classes: DRF permission classes
        throttle_classes: DRF throttle classes

    Returns:
        Configured A2AViewSet class

    Example:
        ```python
        from a2a_drf.factories import create_a2a_viewset
        from myapp.executors import TravelExecutor
        from myapp.cards import travel_card

        TravelViewSet = create_a2a_viewset(
            agent_card=travel_card,
            agent_executor=TravelExecutor,
        )
        ```
    """
    factory = A2AViewSetFactory()

    factory.with_agent_card(agent_card)
    factory.with_executor(agent_executor)

    if storage:
        factory.with_storage(storage)
    if queue:
        factory.with_queue(queue)
    if backend:
        factory.with_backend(backend)
    if authentication_classes:
        factory.with_authentication(authentication_classes)
    if permission_classes:
        factory.with_permissions(permission_classes)
    if throttle_classes:
        factory.with_throttling(throttle_classes)

    return factory.build()


def create_a2a_router(
    viewsets: Dict[str, Type[A2AViewSet]],
    prefix: str = "a2a",
    agent_card_prefix: str = ".well-known",
) -> Any:
    """Create a DRF router with multiple A2A agents.

    Creates URL patterns for multiple agents under a common prefix,
    plus the agent card discovery endpoint.

    Args:
        viewsets: Dict mapping agent names to ViewSet classes
        prefix: URL prefix for all A2A endpoints (default: "a2a")
        agent_card_prefix: Prefix for agent card endpoint

    Returns:
        DRF DefaultRouter instance

    Example:
        ```python
        from a2a_drf.factories import create_a2a_router

        router = create_a2a_router({
            "travel": TravelViewSet,
            "code": CodeAssistantViewSet,
        }, prefix="agents")

        urlpatterns = [
            path("api/", include(router.urls)),
        ]
        ```
    """
    from rest_framework.routers import DefaultRouter
    from django.urls import path, include

    router = DefaultRouter()

    # Register each agent viewset
    for name, viewset in viewsets.items():
        router.register(name, viewset, basename=name)

    return router
