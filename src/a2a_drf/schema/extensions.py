"""OpenAPI schema extensions for drf-spectacular.

Provides schema customizations for A2A endpoints to generate
proper OpenAPI documentation.

To use, add to DRF Spectacular settings:
    SPECTACULAR_SETTINGS = {
        'EXTENSIONS': [
            'a2a_drf.schema.extensions.A2AViewSetExtension',
        ],
    }
"""

from typing import Any, Dict, List
from drf_spectacular.extensions import OpenApiViewExtension
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiExample


class A2AViewSetExtension(OpenApiViewExtension):
    """Schema extension for A2A ViewSets.

    Adds proper OpenAPI documentation for A2A protocol endpoints.
    """

    target_class = "a2a_drf.viewsets.A2AViewSet"
    match_subclasses = True

    def view_replacement(self) -> Any:
        """Replace view with documented version."""
        from rest_framework import viewsets
        from drf_spectacular.utils import extend_schema_view

        @extend_schema_view(
            rpc=extend_schema(
                summary="A2A JSON-RPC Endpoint",
                description="""
                Main A2A protocol endpoint supporting all JSON-RPC methods:
                
                - **tasks/send** - Submit a new task
                - **tasks/sendSubscribe** - Submit and include stream URL
                - **message/stream** - Submit and stream events over SSE
                - **tasks/resubscribe** - Resume a task stream from an event id
                - **tasks/get** - Get task status and results
                - **tasks/cancel** - Cancel a running task
                
                All requests follow JSON-RPC 2.0 format. Error responses are returned
                as JSON-RPC error envelopes with HTTP 200.
                """,
                request={
                    "application/json": {
                        "schema": {
                            "type": "object",
                            "properties": {
                                "jsonrpc": {"type": "string", "enum": ["2.0"]},
                                "method": {"type": "string"},
                                "params": {"type": "object"},
                                "id": {"type": "string"},
                            },
                            "required": ["jsonrpc", "method"],
                        }
                    }
                },
                responses={
                    200: {
                        "description": "JSON-RPC success or error response",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "jsonrpc": {"type": "string"},
                                        "result": {"type": "object"},
                                        "id": {"type": "string"},
                                    },
                                }
                            }
                        },
                    },
                    400: {"description": "Parse/validation error"},
                    404: {"description": "Unknown method or missing task"},
                    409: {"description": "Task conflict (e.g. not cancelable)"},
                    500: {"description": "Server error"},
                },
                examples=[
                    OpenApiExample(
                        "Send Task",
                        value={
                            "jsonrpc": "2.0",
                            "method": "tasks/send",
                            "params": {
                                "id": "task-123",
                                "message": {
                                    "role": "user",
                                    "parts": [{"type": "text", "text": "Hello"}],
                                },
                            },
                            "id": "req-1",
                        },
                        request_only=True,
                    ),
                    OpenApiExample(
                        "Get Task",
                        value={
                            "jsonrpc": "2.0",
                            "method": "tasks/get",
                            "params": {"id": "task-123"},
                            "id": "req-2",
                        },
                        request_only=True,
                    ),
                ],
            ),
            stream=extend_schema(
                summary="Task Event Stream (SSE)",
                description="""
                Server-sent events endpoint for real-time task updates.
                
                Returns a stream of events as the task progresses:
                - **task.status** - Status updates
                - **task.artifact** - Artifact updates
                - **task.completed** - Task completion
                - **task.failed** - Task failure
                - **task.canceled** - Task cancellation
                
                Use the `last_id` query parameter to resume from a specific event.
                """,
                parameters=[
                    OpenApiParameter(
                        name="last_id",
                        type=str,
                        location=OpenApiParameter.QUERY,
                        description="Event ID to resume from",
                        required=False,
                    ),
                ],
                responses={
                    200: {
                        "description": "SSE stream",
                        "content": {
                            "text/event-stream": {
                                "schema": {"type": "string"},
                                "example": 'data: {"type": "task.status", "status": {"state": "working"}}\n\n',
                            }
                        },
                    }
                },
            ),
            agent_card_view=extend_schema(
                summary="Agent Card",
                description="""
                Returns the agent card containing capabilities, skills, and metadata.
                
                A2A-DRF exposes this card at `/card/`.
                """,
                responses={
                    200: {
                        "description": "Agent card",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "name": {"type": "string"},
                                        "description": {"type": "string"},
                                        "url": {"type": "string", "format": "uri"},
                                        "version": {"type": "string"},
                                        "capabilities": {"type": "object"},
                                        "skills": {"type": "array", "items": {"type": "object"}},
                                    },
                                }
                            }
                        },
                    },
                    404: {"description": "Agent card not configured"},
                },
            ),
        )
        class DocumentedA2AViewSet(viewsets.ViewSet):
            pass

        return DocumentedA2AViewSet


# Custom schema preprocessor for A2A operations
def preprocess_a2a_schema(endpoints: List[Any], **kwargs: Any) -> List[Any]:
    """Preprocess endpoints to add A2A-specific documentation.

    Args:
        endpoints: List of endpoint tuples (path, method, callback)

    Returns:
        Modified endpoints list
    """
    for path, method, callback in endpoints:
        # Add operation IDs for better client generation
        if hasattr(callback, "cls") and "A2A" in callback.cls.__name__:
            if "rpc" in path:
                callback.kwargs["operation_id"] = f"a2a_{path.replace('/', '_')}_rpc"
            elif "stream" in path:
                callback.kwargs["operation_id"] = f"a2a_{path.replace('/', '_')}_stream"
            elif "card" in path:
                callback.kwargs["operation_id"] = f"a2a_{path.replace('/', '_')}_card"

    return endpoints
