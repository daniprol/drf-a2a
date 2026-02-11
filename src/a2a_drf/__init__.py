"""A2A-DRF: Production-ready A2A protocol for Django REST Framework.

A simple, DRF-native implementation using a2a-sdk pydantic types.

Example:
    # Simple usage with defaults
    from a2a.types import AgentCard, AgentSkill, AgentCapabilities
    from a2a_drf import create_a2a_viewset, a2a_patterns

    agent_card = AgentCard(
        name="Travel Agent",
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

    # Configuration in settings.py
    A2A_DRF = {
        'STORAGE_BACKEND': 'django',  # or 'a2a_drf.storage.django:DjangoTaskStorage'
        'QUEUE_BACKEND': 'redis',
        'QUEUE_KWARGS': {'redis_url': 'redis://localhost:6379/0'},
    }
"""

__version__ = "0.1.0"

# Core
# Types (re-exported from a2a-sdk)
# Exceptions
from a2a.types import (
    A2AError,
    AgentCapabilities,
    AgentCard,
    AgentSkill,
    Artifact,
    Message,
    Task,
    TaskNotCancelableError,
    TaskNotFoundError,
    TaskState,
    TaskStatus,
)

from a2a_drf.factories import create_a2a_viewset
from a2a_drf.settings import A2ADrfSettings, get_a2a_settings, load_backend_class
from a2a_drf.urls import a2a_patterns, create_a2a_router
from a2a_drf.viewsets import A2AViewSet

__all__ = [
    "A2ADrfSettings",
    # Exceptions
    "A2AError",
    # Core
    "A2AViewSet",
    "AgentCapabilities",
    # Types
    "AgentCard",
    "AgentSkill",
    "Artifact",
    "Message",
    "Task",
    "TaskNotCancelableError",
    "TaskNotFoundError",
    "TaskState",
    "TaskStatus",
    "__version__",
    "a2a_patterns",
    "create_a2a_router",
    "create_a2a_viewset",
    # Settings
    "get_a2a_settings",
    "load_backend_class",
]
