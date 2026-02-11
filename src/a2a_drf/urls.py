"""URL routing for A2A-DRF.

Provides URL patterns and utilities for wiring up A2A endpoints.

Example:
    ```python
    # urls.py
    from django.urls import path, include
    from a2a_drf.urls import a2a_patterns
    from myapp.agents import TravelViewSet, CodeViewSet

    urlpatterns = [
        # Single agent
        path("agents/travel/", include(a2a_patterns(TravelViewSet))),
        path("agents/code/", include(a2a_patterns(CodeViewSet))),

        # Or use the router
        path("api/", include(a2a_router.urls)),
    ]
    ```
"""

from typing import Type, List, Optional
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework.urlpatterns import format_suffix_patterns

from a2a_drf.viewsets import A2AViewSet


def get_a2a_urlpatterns(viewset: Type[A2AViewSet], basename: Optional[str] = None) -> List:
    """Generate URL patterns for an A2A ViewSet.

    Creates routes for:
    - POST /rpc - JSON-RPC endpoint
    - GET /<task_id>/stream/ - SSE streaming
    - GET /card/ - Agent card

    Args:
        viewset: A2A ViewSet class
        basename: Base name for URL patterns

    Returns:
        List of URL patterns
    """
    basename = basename or viewset.__name__.lower().replace("viewset", "")

    patterns = [
        # JSON-RPC endpoint
        path("rpc/", viewset.as_view({"post": "rpc"}), name=f"{basename}-rpc"),
        # Task streaming endpoint
        path("<str:pk>/stream/", viewset.as_view({"get": "stream"}), name=f"{basename}-stream"),
        # Agent card endpoint
        path("card/", viewset.as_view({"get": "agent_card_view"}), name=f"{basename}-card"),
    ]

    return patterns


def a2a_patterns(viewset: Type[A2AViewSet], basename: Optional[str] = None) -> List:
    """Get URL patterns for an A2A agent (convenience alias).

    Args:
        viewset: A2A ViewSet class
        basename: Base name for URL patterns

    Returns:
        List of URL patterns
    """
    return get_a2a_urlpatterns(viewset, basename)


class A2ARouter(DefaultRouter):
    """Custom router for A2A endpoints with agent card support.

    Automatically creates routes for:
    - JSON-RPC endpoint at /<agent>/rpc/
    - Streaming at /<agent>/<task_id>/stream/
    - Agent card at /<agent>/card/
    - Well-known endpoint at /.well-known/agent.json
    """

    def __init__(self, *args, **kwargs):
        """Initialize router with A2A defaults."""
        super().__init__(*args, **kwargs)
        self._agent_viewsets: dict = {}

    def register(
        self, prefix: str, viewset: Type[A2AViewSet], basename: Optional[str] = None
    ) -> None:
        """Register an A2A agent ViewSet.

        Args:
            prefix: URL prefix for this agent
            viewset: A2A ViewSet class
            basename: Base name for URL patterns
        """
        super().register(prefix, viewset, basename=basename)
        self._agent_viewsets[prefix] = viewset

    def get_urls(self) -> List:
        """Generate URL patterns including agent cards."""
        urls = super().get_urls()

        # Add well-known agent.json endpoint for each agent
        for prefix, viewset in self._agent_viewsets.items():
            # Agent card at /<prefix>/card/
            urls.append(
                path(
                    f"{prefix}/card/",
                    viewset.as_view({"get": "agent_card_view"}),
                    name=f"{prefix}-card",
                )
            )

        return urls


def create_well_known_urls(viewsets: dict) -> List:
    """Create well-known URL patterns for agent discovery.

    Creates /.well-known/agent.json endpoints for agent discovery.

    Args:
        viewsets: Dict mapping agent names to ViewSet classes

    Returns:
        List of URL patterns
    """
    patterns = []

    for name, viewset in viewsets.items():
        patterns.append(
            path(
                f".well-known/{name}/agent.json",
                viewset.as_view({"get": "agent_card_view"}),
                name=f"well-known-{name}-card",
            )
        )

    return patterns


# Default router instance
a2a_router = A2ARouter()


# Common URL patterns
def get_default_urlpatterns() -> List:
    """Get default A2A URL patterns.

    Returns:
        List of URL patterns for common A2A endpoints
    """
    return [
        path("", include(a2a_router.urls)),
    ]
