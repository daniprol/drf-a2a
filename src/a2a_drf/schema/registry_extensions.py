"""OpenAPI schema extensions for registry endpoints."""

from __future__ import annotations

from typing import Any

from drf_spectacular.extensions import OpenApiViewExtension
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, extend_schema


class RegistryViewSetExtension(OpenApiViewExtension):
    """Schema extension for registry APIs."""

    target_class = "a2a_drf.registry.viewsets.RegistryViewSet"
    match_subclasses = True

    def view_replacement(self) -> Any:
        from drf_spectacular.utils import extend_schema_view
        from rest_framework import viewsets

        @extend_schema_view(
            list=extend_schema(
                summary="List/Search registry agents",
                parameters=[
                    OpenApiParameter("q", str, OpenApiParameter.QUERY, required=False),
                    OpenApiParameter("skill", str, OpenApiParameter.QUERY, required=False),
                    OpenApiParameter("tag", str, OpenApiParameter.QUERY, required=False),
                    OpenApiParameter("semantic", bool, OpenApiParameter.QUERY, required=False),
                    OpenApiParameter("hybrid", bool, OpenApiParameter.QUERY, required=False),
                    OpenApiParameter("limit", int, OpenApiParameter.QUERY, required=False),
                    OpenApiParameter("offset", int, OpenApiParameter.QUERY, required=False),
                ],
            ),
            create=extend_schema(
                summary="Register agent",
                description="Register a local or third-party agent by card payload or card URL.",
            ),
            retrieve=extend_schema(summary="Get one registry agent"),
            partial_update=extend_schema(summary="Patch registry agent"),
            destroy=extend_schema(summary="Delete registry agent"),
            refresh=extend_schema(summary="Refresh agent card from card_url"),
            health=extend_schema(summary="Run agent card health check"),
            extensions=extend_schema(summary="List extension URIs"),
            jsonrpc=extend_schema(
                summary="Registry JSON-RPC endpoint",
                examples=[
                    OpenApiExample(
                        "Search agents",
                        value={
                            "jsonrpc": "2.0",
                            "method": "registry.searchAgents",
                            "params": {"q": "travel", "limit": 10},
                            "id": "req-1",
                        },
                    )
                ],
            ),
            proxy_rpc=extend_schema(summary="Gateway proxy JSON-RPC call to agent"),
            proxy_stream=extend_schema(summary="Gateway proxy stream from agent"),
            well_known_index=extend_schema(summary="Well-known public agent index"),
            well_known_card=extend_schema(summary="Well-known public agent card"),
        )
        class DocumentedRegistryViewSet(viewsets.ViewSet):
            pass

        return DocumentedRegistryViewSet
