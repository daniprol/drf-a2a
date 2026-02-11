"""A2A-DRF: Production-ready A2A protocol for Django REST Framework.

A simple, DRF-native implementation using a2a-sdk pydantic types.

Example:
    ```python
    from a2a.types import AgentCard, AgentSkill, AgentCapabilities
    from a2a_drf import create_a2a_viewset, a2a_patterns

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

    # URLs
    from django.urls import path, include
    urlpatterns = [
        path('agents/travel/', include(a2a_patterns(TravelViewSet))),
    ]
    ```
"""

__version__ = "0.1.0"

# Core
from a2a_drf.viewsets import A2AViewSet
from a2a_drf.factories import create_a2a_viewset
from a2a_drf.urls import a2a_patterns

# Types (re-exported from a2a-sdk)
from a2a_drf.types import (
    AgentCard,
    AgentSkill,
    AgentCapabilities,
    Task,
    TaskStatus,
    TaskState,
    Message,
    Artifact,
)

# Exceptions
from a2a_drf.exceptions import (
    A2ADRFError,
    TaskNotFoundError,
)

__all__ = [
    "__version__",
    # Core
    "A2AViewSet",
    "create_a2a_viewset",
    "a2a_patterns",
    # Types
    "AgentCard",
    "AgentSkill",
    "AgentCapabilities",
    "Task",
    "TaskStatus",
    "TaskState",
    "Message",
    "Artifact",
    # Exceptions
    "A2ADRFError",
    "TaskNotFoundError",
]
