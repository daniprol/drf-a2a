"""URL configuration for agent_app.

Demonstrates how to set up multiple A2A agents in a single Django app.
"""

from django.urls import path, include
from a2a_drf.factories import create_a2a_viewset
from a2a_drf.urls import a2a_patterns

from agent_app.cards import (
    travel_agent_card,
    code_assistant_card,
    long_running_card,
)
from agent_app.executors import (
    TravelAgentExecutor,
    CodeAssistantExecutor,
    LongRunningExecutor,
)


# Create viewsets using the factory pattern
TravelViewSet = create_a2a_viewset(
    agent_card=travel_agent_card,
    agent_executor=TravelAgentExecutor,
)

CodeAssistantViewSet = create_a2a_viewset(
    agent_card=code_assistant_card,
    agent_executor=CodeAssistantExecutor,
)

LongRunningViewSet = create_a2a_viewset(
    agent_card=long_running_card,
    agent_executor=LongRunningExecutor,
)


# URL patterns
urlpatterns = [
    # Travel Agent endpoints
    path("travel/", include(a2a_patterns(TravelViewSet, basename="travel"))),
    # Code Assistant endpoints
    path("code/", include(a2a_patterns(CodeAssistantViewSet, basename="code"))),
    # Long Running Task endpoints
    path("long-running/", include(a2a_patterns(LongRunningViewSet, basename="long-running"))),
]
