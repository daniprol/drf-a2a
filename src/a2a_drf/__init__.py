"""A2A-DRF: Production-ready A2A protocol implementation for Django REST Framework.

A2A-DRF combines the simplicity of FastA2A with the completeness of the official
A2A Python SDK, providing a clean, DRF-native implementation for building A2A agents.

Example:
    ```python
    from a2a_drf.factories import create_a2a_viewset
    from myapp.executors import TravelAgent
    from myapp.cards import travel_card

    # Create agent endpoint
    TravelViewSet = create_a2a_viewset(
        agent_card=travel_card,
        agent_executor=TravelAgent,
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
__author__ = "Your Name"
__email__ = "your@email.com"

# Core types
from a2a_drf.types import (
    Task,
    TaskStatus,
    TaskSubmission,
)

# Exceptions
from a2a_drf.exceptions import (
    A2AException,
    A2AParseError,
    A2AInvalidRequest,
    A2AMethodNotFound,
    A2AInvalidParams,
    A2AInternalError,
    A2ATaskNotFound,
    A2ATaskCancelFailed,
    A2AServerError,
)

# ViewSets
from a2a_drf.viewsets import A2AViewSet

# Factories
from a2a_drf.factories import (
    create_a2a_viewset,
    create_a2a_router,
    A2AViewSetFactory,
)

# URL utilities
from a2a_drf.urls import (
    a2a_patterns,
    A2ARouter,
    get_a2a_urlpatterns,
)

__all__ = [
    # Version
    "__version__",
    # Types
    "Task",
    "TaskStatus",
    "TaskSubmission",
    # Exceptions
    "A2AException",
    "A2AParseError",
    "A2AInvalidRequest",
    "A2AMethodNotFound",
    "A2AInvalidParams",
    "A2AInternalError",
    "A2ATaskNotFound",
    "A2ATaskCancelFailed",
    "A2AServerError",
    # ViewSets
    "A2AViewSet",
    # Factories
    "create_a2a_viewset",
    "create_a2a_router",
    "A2AViewSetFactory",
    # URLs
    "a2a_patterns",
    "A2ARouter",
    "get_a2a_urlpatterns",
]
