"""A2A-DRF: Production-ready A2A protocol implementation for Django REST Framework.

A2A-DRF combines the simplicity of FastA2A with the completeness of the official
A2A Python SDK, providing a clean, DRF-native implementation for building A2A agents.

All types are from a2a-sdk (pydantic v2 models), providing automatic validation,
camelCase/snake_case conversion, and OpenAPI schema generation.

Example:
    ```python
    from a2a.types import AgentCard, AgentSkill, AgentCapabilities
    from a2a_drf.factories import create_a2a_viewset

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

    # Wire up URLs
    from django.urls import path, include
    from a2a_drf.urls import a2a_patterns

    urlpatterns = [
        path('agents/travel/', include(a2a_patterns(TravelViewSet))),
    ]
    ```
"""

__version__ = "0.1.0"
__author__ = "A2A-DRF Team"
__email__ = "team@a2a-drf.dev"

# Core exports
from a2a_drf.viewsets import A2AViewSet
from a2a_drf.factories import (
    create_a2a_viewset,
    create_a2a_router,
    A2AViewSetFactory,
)

# Types (re-exported from a2a-sdk)
from a2a_drf.types import (
    AgentCard,
    AgentSkill,
    AgentCapabilities,
    Task,
    TaskStatus,
    TaskState,
    Message,
    TextPart,
    FilePart,
    DataPart,
    Artifact,
    SendTaskRequest,
    GetTaskRequest,
    CancelTaskRequest,
    SendTaskResponse,
    GetTaskResponse,
    TaskStatusUpdateEvent,
    TaskArtifactUpdateEvent,
)

# Exceptions
from a2a_drf.exceptions import (
    A2ADRFError,
    A2AError,
    TaskNotFoundError,
    TaskNotCancelableError,
)

__all__ = [
    # Version
    "__version__",
    # Core classes
    "A2AViewSet",
    "create_a2a_viewset",
    "create_a2a_router",
    "A2AViewSetFactory",
    # Types from a2a-sdk
    "AgentCard",
    "AgentSkill",
    "AgentCapabilities",
    "Task",
    "TaskStatus",
    "TaskState",
    "Message",
    "TextPart",
    "FilePart",
    "DataPart",
    "Artifact",
    "SendTaskRequest",
    "GetTaskRequest",
    "CancelTaskRequest",
    "SendTaskResponse",
    "GetTaskResponse",
    "TaskStatusUpdateEvent",
    "TaskArtifactUpdateEvent",
    # Exceptions
    "A2ADRFError",
    "A2AError",
    "TaskNotFoundError",
    "TaskNotCancelableError",
]
