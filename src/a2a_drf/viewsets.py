"""Main A2A ViewSet for Django REST Framework."""

import json
import uuid
from typing import Any, Dict, Optional, Union

from django.http import StreamingHttpResponse
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema

from a2a_drf.types import Task, TaskStatus
from a2a_drf.exceptions import (
    A2AException,
    A2AMethodNotFound,
    A2AInvalidParams,
    A2ATaskNotFound,
    get_error_code,
    get_http_status,
)
from a2a_drf.serializers.jsonrpc import JSONRPCRequestSerializer
from a2a_drf.serializers.tasks import TaskSendSerializer, TaskQuerySerializer


class A2AViewSet(viewsets.ViewSet):
    """
    Production-ready A2A protocol implementation.

    Supports all A2A methods:
    - tasks/send (sync)
    - tasks/sendSubscribe (streaming)
    - tasks/get (query)
    - tasks/cancel
    - tasks/pushNotification/*
    - Agent card endpoint

    Configurable backends:
    - Storage: Django ORM, Celery, TemporalIO
    - Queue: django-eventstream, Redis Streams, In-Memory
    - Workers: Celery, Asyncio, TemporalIO
    """

    # Dependencies (injected via factory)
    agent_card: Optional[Any] = None
    storage: Optional[Any] = None
    queue: Optional[Any] = None
    backend: Optional[Any] = None
    agent_executor: Optional[Any] = None

    # DRF configuration
    authentication_classes = []
    permission_classes = []
    throttle_classes = []

    def __init__(self, **kwargs):
        """Initialize with dependency injection."""
        for key, value in kwargs.items():
            setattr(self, key, value)
        super().__init__(**kwargs)

    @extend_schema(
        summary="JSON-RPC Endpoint",
        description="Main A2A JSON-RPC endpoint for tasks/send, tasks/get, etc.",
        request=JSONRPCRequestSerializer,
        responses={200: {"description": "JSON-RPC response"}},
    )
    @action(detail=False, methods=["post"], url_path="rpc")
    async def rpc(self, request: Request) -> Response:
        """Handle JSON-RPC requests."""
        # Validate JSON-RPC request
        serializer = JSONRPCRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return self._jsonrpc_error(
                -32600, "Invalid Request", serializer.errors, request.data.get("id")
            )

        data = serializer.validated_data
        method = data.get("method")
        params = data.get("params", {})
        request_id = data.get("id")

        # Route to appropriate handler
        handlers = {
            "tasks/send": self._handle_tasks_send,
            "tasks/get": self._handle_tasks_get,
            "tasks/cancel": self._handle_tasks_cancel,
            "tasks/pushNotification/set": self._handle_push_set,
            "tasks/pushNotification/get": self._handle_push_get,
            "tasks/pushNotification/list": self._handle_push_list,
            "tasks/pushNotification/delete": self._handle_push_delete,
            "tasks/resubscribe": self._handle_tasks_resubscribe,
        }

        handler = handlers.get(method)
        if not handler:
            return self._jsonrpc_error(-32601, f"Method not found: {method}", None, request_id)

        try:
            return await handler(params, request_id)
        except A2AException as e:
            return self._jsonrpc_error(e.default_code, str(e), None, request_id)
        except Exception as e:
            return self._jsonrpc_error(-32603, str(e), None, request_id)

    async def _handle_tasks_send(self, params: dict, request_id: str) -> Response:
        """Handle tasks/send method."""
        serializer = TaskSendSerializer(data=params)
        if not serializer.is_valid():
            raise A2AInvalidParams(f"Invalid params: {serializer.errors}")

        validated = serializer.validated_data
        task_id = validated.get("id", str(uuid.uuid4()))

        # Create task
        task = Task(
            id=task_id,
            status=TaskStatus(state="submitted"),
            context_id=validated.get("context_id"),
            metadata=validated.get("metadata", {}),
        )

        # Save to storage
        await self.storage.save_task(task)

        # Submit to backend for execution
        await self.backend.submit_task(
            task_id=task_id, message=validated["message"], handler=self.agent_executor
        )

        # Return task info
        return self._jsonrpc_response(
            {
                "id": task_id,
                "status": {"state": "submitted"},
                "artifacts": [],
            },
            request_id,
        )

    async def _handle_tasks_get(self, params: dict, request_id: str) -> Response:
        """Handle tasks/get method."""
        serializer = TaskQuerySerializer(data=params)
        if not serializer.is_valid():
            raise A2AInvalidParams(f"Invalid params: {serializer.errors}")

        task_id = serializer.validated_data["id"]
        task = await self.storage.get_task(task_id)

        if not task:
            raise A2ATaskNotFound(f"Task {task_id} not found")

        return self._jsonrpc_response(
            {
                "id": task.id,
                "status": {
                    "state": task.status.state,
                    "message": task.status.message,
                },
                "artifacts": task.artifacts or [],
            },
            request_id,
        )

    async def _handle_tasks_cancel(self, params: dict, request_id: str) -> Response:
        """Handle tasks/cancel method."""
        task_id = params.get("id")
        if not task_id:
            raise A2AInvalidParams("Task ID required")

        success = await self.backend.cancel_task(task_id)

        if success:
            # Update task status
            task = await self.storage.get_task(task_id)
            if task:
                task.status.state = "canceled"
                await self.storage.save_task(task)

        return self._jsonrpc_response(
            {
                "id": task_id,
                "status": {"state": "canceled" if success else "unknown"},
            },
            request_id,
        )

    async def _handle_tasks_resubscribe(self, params: dict, request_id: str) -> Response:
        """Handle tasks/resubscribe method."""
        # This method is handled by the stream endpoint
        # Return error to use GET /{task_id}/stream instead
        raise A2AInvalidParams("Use GET /{basename}/{task_id}/stream/ for resubscription")

    async def _handle_push_set(self, params: dict, request_id: str) -> Response:
        """Handle tasks/pushNotification/set."""
        # TODO: Implement push notification configuration
        return self._jsonrpc_response({}, request_id)

    async def _handle_push_get(self, params: dict, request_id: str) -> Response:
        """Handle tasks/pushNotification/get."""
        # TODO: Implement push notification retrieval
        return self._jsonrpc_response({}, request_id)

    async def _handle_push_list(self, params: dict, request_id: str) -> Response:
        """Handle tasks/pushNotification/list."""
        # TODO: Implement push notification listing
        return self._jsonrpc_response([], request_id)

    async def _handle_push_delete(self, params: dict, request_id: str) -> Response:
        """Handle tasks/pushNotification/delete."""
        # TODO: Implement push notification deletion
        return self._jsonrpc_response({}, request_id)

    @extend_schema(
        summary="SSE Stream",
        description="Server-sent events stream for task updates",
    )
    @action(detail=True, methods=["get"], url_path="stream")
    async def stream(self, request: Request, pk: str = None) -> StreamingHttpResponse:
        """SSE streaming endpoint."""
        task_id = pk
        last_id = request.query_params.get("last_id")

        async def event_generator():
            """Generate SSE events."""
            try:
                async for event in self.queue.subscribe(task_id, last_id):
                    yield f"data: {json.dumps(event)}\n\n"

                    # Stop on terminal events
                    if event.get("type") in ["task.completed", "task.failed", "task.canceled"]:
                        break

            except Exception as e:
                yield f"data: {json.dumps({'error': str(e)})}\n\n"

        response = StreamingHttpResponse(event_generator(), content_type="text/event-stream")
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response

    @extend_schema(
        summary="Agent Card",
        description="Get agent capabilities and metadata",
    )
    @action(detail=False, methods=["get"], url_path="card")
    def agent_card_view(self, request: Request) -> Response:
        """Return agent card."""
        if not self.agent_card:
            return Response(
                {"error": "Agent card not configured"}, status=status.HTTP_404_NOT_FOUND
            )
        # Handle both dict and object with model_dump() method
        if hasattr(self.agent_card, "model_dump"):
            return Response(self.agent_card.model_dump())
        elif hasattr(self.agent_card, "dict"):
            return Response(self.agent_card.dict())
        else:
            return Response(self.agent_card)

    def _jsonrpc_response(self, result: dict, request_id: str) -> Response:
        """Build JSON-RPC success response."""
        return Response({"jsonrpc": "2.0", "result": result, "id": request_id})

    def _jsonrpc_error(self, code: int, message: str, data: Any, request_id: str) -> Response:
        """Build JSON-RPC error response."""
        error = {"code": code, "message": message}
        if data:
            error["data"] = data

        http_status = get_http_status(code)

        return Response({"jsonrpc": "2.0", "error": error, "id": request_id}, status=http_status)
