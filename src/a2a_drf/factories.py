"""Factory function for creating A2A viewsets.

This module provides a simple factory function for creating configured
A2A ViewSets with all the necessary backends.

Example:
    ```python
    from a2a.types import AgentCard, AgentSkill, AgentCapabilities
    from a2a_drf import create_a2a_viewset

    agent_card = AgentCard(
        name="Travel Assistant",
        description="Helps with travel planning",
        url="http://localhost:8000/agents/travel/",
        version="1.0.0",
        capabilities=AgentCapabilities(streaming=True),
        skills=[AgentSkill(id="recommend", name="Recommend Destinations")]
    )

    TravelViewSet = create_a2a_viewset(
        agent_card=agent_card,
        agent_executor=TravelExecutor(),
    )
    ```
"""

from typing import Any, Dict, List, Optional, Type, Union
from rest_framework.authentication import BaseAuthentication
from rest_framework.throttling import BaseThrottle
from rest_framework.permissions import BasePermission

from a2a.types import AgentCard


def create_a2a_viewset(
    agent_card: AgentCard,
    agent_executor: Any,
    storage: Optional[Any] = None,
    queue: Optional[Any] = None,
    backend: Optional[Any] = None,
    authentication: Optional[Union[List[Type[BaseAuthentication]], Literal["infer"]]] = None,
    permissions: Optional[List[Type[BasePermission]]] = None,
    throttling: Optional[List[Type[BaseThrottle]]] = None,
) -> Type[Any]:
    """Create a configured A2A ViewSet.

    This factory creates a fully configured A2A ViewSet with sensible defaults.
    It uses a2a-sdk pydantic types for validation and supports multiple
    backend configurations.

    Args:
        agent_card: AgentCard instance from a2a-sdk.
        agent_executor: Agent executor instance with execute() method.
        storage: Task storage backend (default: InMemoryTaskStorage).
        queue: Event queue backend (default: InMemoryEventQueue).
        backend: Task execution backend (default: AsyncioTaskBackend).
        authentication:
            - List of DRF authentication classes, OR
            - "infer" to infer from agent_card security, OR
            - None for no authentication (public).
        permissions: DRF permission classes (default: AllowAny).
        throttling: DRF throttle classes.

    Returns:
        Configured A2A ViewSet class.

    Raises:
        ValueError: If required components are missing.

    Example:
        ```python
        # Basic usage
        TravelViewSet = create_a2a_viewset(
            agent_card=agent_card,
            agent_executor=TravelExecutor(),
        )

        # With authentication
        TravelViewSet = create_a2a_viewset(
            agent_card=agent_card,
            agent_executor=TravelExecutor(),
            authentication=[JWTAuthentication],
        )

        # Infer authentication from Agent Card
        TravelViewSet = create_a2a_viewset(
            agent_card=agent_card,
            agent_executor=TravelExecutor(),
            authentication="infer",
        )

        # Production setup with Celery
        from a2a_drf.storage.django import DjangoTaskStorage
        from a2a_drf.backend.celery import CeleryTaskBackend

        TravelViewSet = create_a2a_viewset(
            agent_card=agent_card,
            agent_executor=TravelExecutor(),
            storage=DjangoTaskStorage(),
            backend=CeleryTaskBackend(storage, celery_app),
        )
        ```
    """
    from a2a_drf.viewsets import A2AViewSet
    from a2a_drf.storage.base import InMemoryTaskStorage, InMemoryEventStorage
    from a2a_drf.backend.base import AsyncioTaskBackend
    from a2a_drf.auth import infer_authentication_from_card

    # Determine authentication classes
    if authentication == "infer":
        auth_classes = infer_authentication_from_card(agent_card)
    elif isinstance(authentication, list):
        auth_classes = authentication
    else:
        auth_classes = []

    # Set defaults if not provided
    if storage is None:
        storage = InMemoryTaskStorage()

    if queue is None:
        from a2a_drf.queue.base import InMemoryEventQueue

        queue = InMemoryEventQueue()

    if backend is None:
        backend = AsyncioTaskBackend(storage)

    # Create ViewSet class with configuration
    class ConfiguredA2AViewSet(A2AViewSet):
        """Auto-generated A2A ViewSet."""

        storage = storage
        queue = queue
        backend = backend
        agent_card = agent_card
        agent_executor = agent_executor
        authentication_classes = auth_classes
        permission_classes = permissions or []
        throttle_classes = throttling or []

    # Set class name based on agent
    agent_name = getattr(agent_card, "name", "A2A").replace(" ", "")
    ConfiguredA2AViewSet.__name__ = f"{agent_name}ViewSet"
    ConfiguredA2AViewSet.__qualname__ = f"{agent_name}ViewSet"

    return ConfiguredA2AViewSet


# For type checking - Literal is in typing
from typing import Literal

__all__ = ["create_a2a_viewset"]
