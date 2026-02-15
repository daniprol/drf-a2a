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


from django.urls import include, path

from a2a_drf.viewsets import A2AViewSet


def a2a_patterns(viewset: type[A2AViewSet], basename: str | None = None) -> list:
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


class _A2ARouter:
    """Simple router-like wrapper exposing `.urls` for `include()`."""

    def __init__(self, mapping: dict[str, type[A2AViewSet]]):
        self.urls = []
        for prefix, viewset in mapping.items():
            prefix = prefix.strip("/")
            basename = prefix.replace("/", "-")
            self.urls.append(path(f"{prefix}/", include(a2a_patterns(viewset, basename=basename))))


def create_a2a_router(mapping: dict[str, type[A2AViewSet]]) -> _A2ARouter:
    """Create a simple router-compatible wrapper for multiple A2A viewsets."""
    return _A2ARouter(mapping)


def create_registry_router():
    """Create a simple router-like object for registry endpoints."""
    from a2a_drf.registry.urls import registry_patterns

    class _RegistryRouter:
        def __init__(self):
            self.urls = [path("registry/", include(registry_patterns()))]

    return _RegistryRouter()


# Allows `include("a2a_drf.urls")` without configuration errors.
urlpatterns: list = []


__all__ = ["a2a_patterns", "create_a2a_router", "create_registry_router"]
