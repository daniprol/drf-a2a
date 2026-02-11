"""URL patterns for A2A-DRF.

This module provides simple URL pattern helpers for wiring up A2A endpoints.

Example:
    ```python
    from django.urls import path, include
    from a2a_drf import create_a2a_viewset, a2a_patterns

    TravelViewSet = create_a2a_viewset(...)

    urlpatterns = [
        path('agents/travel/', include(a2a_patterns(TravelViewSet))),
    ]
    ```
"""

from typing import List, Type
from django.urls import path

from a2a_drf.viewsets import A2AViewSet


def a2a_patterns(viewset: Type[A2AViewSet], basename: str = None) -> List:
    """Generate URL patterns for an A2A ViewSet.

    Creates:
    - POST /rpc/ - JSON-RPC endpoint
    - GET /<task_id>/stream/ - SSE streaming
    - GET /card/ - Agent card

    Args:
        viewset: A2A ViewSet class.
        basename: Base name for URL patterns (auto-generated if not provided).

    Returns:
        List of URL patterns.
    """
    basename = basename or viewset.__name__.lower().replace("viewset", "")

    return [
        path("rpc/", viewset.as_view({"post": "rpc"}), name=f"{basename}-rpc"),
        path("<str:pk>/stream/", viewset.as_view({"get": "stream"}), name=f"{basename}-stream"),
        path("card/", viewset.as_view({"get": "agent_card_view"}), name=f"{basename}-card"),
    ]


__all__ = ["a2a_patterns"]
