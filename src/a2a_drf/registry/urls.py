"""URL helpers and defaults for registry endpoints."""

from __future__ import annotations

from django.urls import path

from a2a_drf.registry.viewsets import RegistryViewSet


def registry_patterns(viewset: type[RegistryViewSet] = RegistryViewSet) -> list:
    """Build URL patterns for registry APIs."""
    return [
        path("agents/", viewset.as_view({"get": "list", "post": "create"}), name="registry-agents"),
        path(
            "agents/<str:pk>/",
            viewset.as_view({"get": "retrieve", "patch": "partial_update", "delete": "destroy"}),
            name="registry-agent-detail",
        ),
        path(
            "agents/<str:pk>/refresh/",
            viewset.as_view({"post": "refresh"}),
            name="registry-agent-refresh",
        ),
        path(
            "agents/<str:pk>/health/",
            viewset.as_view({"post": "health"}),
            name="registry-agent-health",
        ),
        path(
            "agents/<str:pk>/rpc/",
            viewset.as_view({"post": "proxy_rpc"}),
            name="registry-agent-rpc",
        ),
        path(
            "agents/<str:pk>/stream/",
            viewset.as_view({"get": "proxy_stream"}),
            name="registry-agent-stream",
        ),
        path("extensions/", viewset.as_view({"get": "extensions"}), name="registry-extensions"),
        path("jsonrpc/", viewset.as_view({"post": "jsonrpc"}), name="registry-jsonrpc"),
        path(
            ".well-known/agents/index.json",
            viewset.as_view({"get": "well_known_index"}),
            name="registry-well-known-index",
        ),
        path(
            ".well-known/agents/<str:pk>/card",
            viewset.as_view({"get": "well_known_card"}),
            name="registry-well-known-card",
        ),
    ]


urlpatterns = registry_patterns()


__all__ = ["registry_patterns", "urlpatterns"]
