"""Factory functions for creating A2A viewsets and routers.

This module provides convenient factory functions for creating configured
A2A ViewSets with various backend combinations. Uses a2a-sdk pydantic types
for automatic validation and OpenAPI schema generation.

Example:
    ```python
    # Basic setup with Django ORM + In-Memory
    from a2a_drf.factories import create_a2a_viewset
    from a2a.types import AgentCard, AgentSkill, AgentCapabilities

    agent_card = AgentCard(
        name="Travel Assistant",
        description="Helps with travel planning",
        url="http://localhost:8000/agents/travel/",
        version="1.0.0",
        capabilities=AgentCapabilities(streaming=True),
        skills=[
            AgentSkill(
                id="recommend_destinations",
                name="Recommend Destinations",
                description="Suggests travel destinations",
            )
        ]
    )

    TravelViewSet = create_a2a_viewset(
        agent_card=agent_card,
        agent_executor=TravelExecutor(),
    )

    # Production setup with Celery + Redis + Event Storage
    from a2a_drf.backend.celery import CeleryTaskBackend
    from a2a_drf.storage.django import DjangoTaskStorage, DjangoEventStorage
    from a2a_drf.queue.redis_streams import RedisEventQueue
    import redis.asyncio as aioredis

    redis_client = aioredis.Redis()
    storage = DjangoTaskStorage()
    event_storage = DjangoEventStorage()

    ProductionViewSet = create_a2a_viewset(
        agent_card=agent_card,
        agent_executor=TravelExecutor(),
        storage=storage,
        queue=RedisEventQueue(redis_client, event_storage),
        backend=CeleryTaskBackend(storage, celery_app),
    )
    ```
"""

from typing import Any, Dict, List, Optional, Type, Union
from rest_framework.authentication import BaseAuthentication
from rest_framework.throttling import BaseThrottle
from rest_framework.permissions import BasePermission

from a2a.types import AgentCard

from a2a_drf.viewsets import A2AViewSet
from a2a_drf.storage.base import TaskStorage, InMemoryTaskStorage
from a2a_drf.queue.base import EventQueue, InMemoryEventQueue
from a2a_drf.backend.base import TaskBackend, AsyncioTaskBackend, AgentExecutor


class A2AViewSetFactory:
    """Factory for creating configured A2A ViewSets.

    Provides a fluent interface for configuring all aspects of an A2A agent:
    - Agent card (capabilities, skills, authentication)
    - Storage backend (Django ORM, File-based, In-Memory)
    - Queue backend (In-Memory, Redis, django-eventstream)
    - Task backend (Asyncio, Celery, TemporalIO)
    - Event storage (for replay capability)
    - Authentication & authorization
    - Rate limiting

    Example:
        ```python
        factory = A2AViewSetFactory()

        ViewSet = (factory
            .with_agent_card(agent_card)
            .with_executor(TravelExecutor())
            .with_storage(DjangoTaskStorage())
            .with_queue(RedisEventQueue(redis_client))
            .with_backend(CeleryTaskBackend(storage, celery_app))
            .with_authentication([JWTAuthentication])
            .build())
        ```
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

    def with_agent_card(self, agent_card: AgentCard) -> "A2AViewSetFactory":
        """Set the agent card (capabilities, skills, metadata).

        Args:
            agent_card: AgentCard instance from a2a-sdk.

        Returns:
            Self for method chaining.
        """
        self._config["agent_card"] = agent_card
        return self

    def with_executor(self, executor: AgentExecutor) -> "A2AViewSetFactory":
        """Set the agent executor instance.

        Args:
            executor: Agent executor instance with execute() method.

        Returns:
            Self for method chaining.
        """
        self._config["agent_executor"] = executor
        return self

    def with_storage(self, storage: TaskStorage) -> "A2AViewSetFactory":
        """Set the task storage backend.

        Args:
            storage: TaskStorage implementation (DjangoTaskStorage,
                    FileBasedTaskStorage, InMemoryTaskStorage, etc.)

        Returns:
            Self for method chaining.
        """
        self._config["storage"] = storage
        return self

    def with_queue(self, queue: EventQueue) -> "A2AViewSetFactory":
        """Set the event queue backend.

        Args:
            queue: EventQueue implementation (InMemoryEventQueue,
                   RedisEventQueue, DjangoEventStreamQueue, etc.)

        Returns:
            Self for method chaining.
        """
        self._config["queue"] = queue
        return self

    def with_backend(self, backend: TaskBackend) -> "A2AViewSetFactory":
        """Set the task execution backend.

        Args:
            backend: TaskBackend implementation (AsyncioTaskBackend,
                     CeleryTaskBackend, TemporalTaskBackend)

        Returns:
            Self for method chaining.
        """
        self._config["backend"] = backend
        return self

    def with_authentication(
        self, auth_classes: List[Type[BaseAuthentication]]
    ) -> "A2AViewSetFactory":
        """Set authentication classes.

        Args:
            auth_classes: List of DRF authentication classes.

        Returns:
            Self for method chaining.
        """
        self._config["authentication_classes"] = auth_classes
        return self

    def with_permissions(
        self, permission_classes: List[Type[BasePermission]]
    ) -> "A2AViewSetFactory":
        """Set permission classes.

        Args:
            permission_classes: List of DRF permission classes.

        Returns:
            Self for method chaining.
        """
        self._config["permission_classes"] = permission_classes
        return self

    def with_throttling(self, throttle_classes: List[Type[BaseThrottle]]) -> "A2AViewSetFactory":
        """Set throttle classes.

        Args:
            throttle_classes: List of DRF throttle classes.

        Returns:
            Self for method chaining.
        """
        self._config["throttle_classes"] = throttle_classes
        return self

    def build(self) -> Type[A2AViewSet]:
        """Build and return the configured ViewSet class.

        Returns:
            Configured A2AViewSet class.

        Raises:
            ValueError: If agent_card or agent_executor is not set.
        """
        # Validate required configuration
        if not self._config["agent_card"]:
            raise ValueError("agent_card is required. Use with_agent_card()")

        if not self._config["agent_executor"]:
            raise ValueError("agent_executor is required. Use with_executor()")

        # Set defaults if not provided
        if self._config["storage"] is None:
            self._config["storage"] = InMemoryTaskStorage()

        if self._config["queue"] is None:
            self._config["queue"] = InMemoryEventQueue()

        if self._config["backend"] is None:
            self._config["backend"] = AsyncioTaskBackend(self._config["storage"])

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
        agent_name = "A2A"
        if hasattr(self._config["agent_card"], "name"):
            agent_name = self._config["agent_card"].name.replace(" ", "")

        ConfiguredA2AViewSet.__name__ = f"{agent_name}ViewSet"
        ConfiguredA2AViewSet.__qualname__ = f"{agent_name}ViewSet"

        return ConfiguredA2AViewSet


def create_a2a_viewset(
    agent_card: AgentCard,
    agent_executor: AgentExecutor,
    storage: Optional[TaskStorage] = None,
    queue: Optional[EventQueue] = None,
    backend: Optional[TaskBackend] = None,
    authentication_classes: Optional[List[Type[BaseAuthentication]]] = None,
    permission_classes: Optional[List[Type[BasePermission]]] = None,
    throttle_classes: Optional[List[Type[BaseThrottle]]] = None,
) -> Type[A2AViewSet]:
    """Factory function to create a configured A2A ViewSet.

    This is the simplest way to create an A2A agent endpoint.
    Uses sensible defaults for missing components.

    Args:
        agent_card: AgentCard instance from a2a-sdk.
        agent_executor: Agent executor instance with execute() method.
        storage: Task storage backend (default: InMemoryTaskStorage).
        queue: Event queue backend (default: InMemoryEventQueue).
        backend: Task execution backend (default: AsyncioTaskBackend).
        authentication_classes: DRF authentication classes.
        permission_classes: DRF permission classes.
        throttle_classes: DRF throttle classes.

    Returns:
        Configured A2AViewSet class.

    Example:
        ```python
        from a2a_drf.factories import create_a2a_viewset
        from a2a.types import AgentCard

        agent_card = AgentCard(
            name="Travel Agent",
            description="Helps with travel",
            url="http://localhost:8000/travel/",
            version="1.0.0",
            capabilities=AgentCapabilities(streaming=True),
            skills=[...]
        )

        TravelViewSet = create_a2a_viewset(
            agent_card=agent_card,
            agent_executor=TravelExecutor(),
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


def create_a2a_router(viewsets: Dict[str, Type[A2AViewSet]], prefix: str = "a2a") -> Any:
    """Create a DRF router with multiple A2A agents.

    Creates URL patterns for multiple agents under a common prefix.

    Args:
        viewsets: Dict mapping agent names to ViewSet classes.
        prefix: URL prefix for all A2A endpoints (default: "a2a").

    Returns:
        DRF DefaultRouter instance.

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

    router = DefaultRouter()

    # Register each agent viewset
    for name, viewset in viewsets.items():
        router.register(name, viewset, basename=name)

    return router
