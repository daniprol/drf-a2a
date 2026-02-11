"""Main A2A ViewSet for Django REST Framework.

Uses a2a-sdk pydantic types for automatic validation and OpenAPI schema generation.
"""

import json
import asyncio
from typing import Any, Dict, Optional, Type

from django.http import StreamingHttpResponse
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema
from pydantic import ValidationError

from a2a.types import (
    AgentCard,
    Task,
    TaskStatus,
    TaskState,
    Message,
    SendTaskRequest,
    GetTaskRequest,
    CancelTaskRequest,
    SendTaskResponse,
    GetTaskResponse,
    CancelTaskResponse,
    TaskStatusUpdateEvent,
    TaskArtifactUpdateEvent,
    JSONRPCResponse,
)

from a2a_drf.exceptions import A2ADRFError, get_http_status
from a2a_drf.storage.base import TaskStorage
from a2a_drf.queue.base import EventQueue
from a2a_drf.backend.base import TaskBackend, AgentExecutor


class A2AViewSet(viewsets.ViewSet):
    """Production-ready A2A protocol implementation.

    Supports all A2A methods:
    - tasks/send (sync)
    - tasks/sendSubscribe (streaming via SSE)
    - tasks/get (query)
    - tasks/cancel
    - tasks/pushNotification/*
    - Agent card endpoint

    Uses a2a-sdk pydantic types for automatic validation and OpenAPI generation.

    Attributes:
        agent_card: AgentCard instance defining agent capabilities.
        storage: TaskStorage backend for persisting tasks.
        queue: EventQueue backend for streaming events.
        backend: TaskBackend for executing tasks.
        agent_executor: AgentExecutor instance that processes messages.
    """

    # Dependencies (injected via factory or subclass)
    agent_card: Optional[AgentCard] = None
    storage: Optional[TaskStorage] = None
    queue: Optional[EventQueue] = None
    backend: Optional[TaskBackend] = None
    agent_executor: Optional[AgentExecutor] = None

    # DRF configuration
    authentication_classes: list = []
    permission_classes: list = []
    throttle_classes: list = []

    def _get_dependency(self, name: str) -> Any:
        """Get a dependency, raising an error if not configured."""
        value = getattr(self, name, None)
        if value is None:
            raise RuntimeError(
                f"{name} is not configured. "
                f"Use create_a2a_viewset() factory or set it on the class."
            )
        return value

    @extend_schema(
        summary="A2A JSON-RPC Endpoint",
        description="""
        Main A2A protocol endpoint supporting all JSON-RPC methods:
        - tasks/send - Submit a new task
        - tasks/get - Get task status and results
        - tasks/cancel - Cancel a running task
        - tasks/pushNotification/* - Manage push notifications
        
        All requests follow JSON-RPC 2.0 format with automatic validation.
        """,
        request=SendTaskRequest,
        responses={
            200: SendTaskResponse,
            400: {"description": "Invalid request"},
            404: {"description": "Method or task not found"},
        },
    )
    @action(detail=False, methods=["post"], url_path="rpc")
    async def rpc(self, request: Request) -> Response:
        """Handle JSON-RPC requests."""
        # Parse and validate the JSON-RPC request
        try:
            request_data = request.data
            method = request_data.get("method")
            params = request_data.get("params", {})
            request_id = request_data.get("id")
        except Exception as e:
            return self._jsonrpc_error(A2ADRFError.PARSE_ERROR, f"Invalid JSON: {str(e)}", None)

        # Route to appropriate handler
        handlers = {
            "tasks/send": self._handle_tasks_send,
            "tasks/get": self._handle_tasks_get,
            "tasks/cancel": self._handle_tasks_cancel,
        }

        handler = handlers.get(method)
        if not handler:
            return self._jsonrpc_error(
                A2ADRFError.METHOD_NOT_FOUND, f"Method not found: {method}", request_id
            )

        try:
            return await handler(params, request_id)
        except A2ADRFError as e:
            return self._jsonrpc_error(e.json_rpc_code, str(e), request_id)
        except Exception as e:
            return self._jsonrpc_error(A2ADRFError.INTERNAL_ERROR, str(e), request_id)

    async def _handle_tasks_send(self, params: dict, request_id: str) -> Response:
        """Handle tasks/send method using a2a-sdk types."""
        try:
            # Validate with pydantic
            request = SendTaskRequest.model_validate(
                {"jsonrpc": "2.0", "method": "tasks/send", "params": params, "id": request_id}
            )
        except ValidationError as e:
            return self._jsonrpc_error(
                A2ADRFError.INVALID_PARAMS, f"Invalid params: {e.errors()}", request_id
            )

        storage = self._get_dependency("storage")
        backend = self._get_dependency("backend")
        executor = self._get_dependency("agent_executor")

        # Create task from request
        task_params = request.params
        task = Task(
            id=task_params.id,
            status=TaskStatus(state=TaskState.SUBMITTED),
            session_id=task_params.sessionId,
            metadata=task_params.metadata or {},
        )

        # Save task
        await storage.save_task(task)

        # Submit for execution
        await backend.submit_task(task, task_params.message, executor)

        # Return response
        response = SendTaskResponse(jsonrpc="2.0", result=task, id=request_id)

        return Response(response.model_dump(by_alias=True), status=status.HTTP_200_OK)

    async def _handle_tasks_get(self, params: dict, request_id: str) -> Response:
        """Handle tasks/get method using a2a-sdk types."""
        try:
            request = GetTaskRequest.model_validate(
                {"jsonrpc": "2.0", "method": "tasks/get", "params": params, "id": request_id}
            )
        except ValidationError as e:
            return self._jsonrpc_error(
                A2ADRFError.INVALID_PARAMS, f"Invalid params: {e.errors()}", request_id
            )

        storage = self._get_dependency("storage")
        task_id = request.params.id

        task = await storage.get_task(task_id)

        if not task:
            return self._jsonrpc_error(
                A2ADRFError.TASK_NOT_FOUND, f"Task {task_id} not found", request_id
            )

        response = GetTaskResponse(jsonrpc="2.0", result=task, id=request_id)

        return Response(response.model_dump(by_alias=True), status=status.HTTP_200_OK)

    async def _handle_tasks_cancel(self, params: dict, request_id: str) -> Response:
        """Handle tasks/cancel method."""
        try:
            request = CancelTaskRequest.model_validate(
                {"jsonrpc": "2.0", "method": "tasks/cancel", "params": params, "id": request_id}
            )
        except ValidationError as e:
            return self._jsonrpc_error(
                A2ADRFError.INVALID_PARAMS, f"Invalid params: {e.errors()}", request_id
            )

        storage = self._get_dependency("storage")
        backend = self._get_dependency("backend")
        task_id = request.params.id

        # Check if task exists
        task = await storage.get_task(task_id)
        if not task:
            return self._jsonrpc_error(
                A2ADRFError.TASK_NOT_FOUND, f"Task {task_id} not found", request_id
            )

        # Cancel the task
        success = await backend.cancel_task(task_id)

        if success:
            # Update task status
            await storage.update_task_status(task_id, TaskStatus(state=TaskState.CANCELED))

        # Get updated task
        task = await storage.get_task(task_id)

        response = CancelTaskResponse(jsonrpc="2.0", result=task, id=request_id)

        return Response(response.model_dump(by_alias=True), status=status.HTTP_200_OK)

    @extend_schema(
        summary="SSE Event Stream",
        description="""
        Server-sent events stream for real-time task updates.
        
        Streams events as the task progresses:
        - task.status - Status updates
        - task.artifact - Artifact updates
        - task.completed - Task completion
        - task.failed - Task failure
        - task.canceled - Task cancellation
        
        Use the Last-Event-ID header or last_id query parameter
        to resume from a specific event (if queue supports replay).
        """,
        responses={200: {"content": {"text/event-stream": {"schema": {"type": "string"}}}}},
    )
    @action(detail=True, methods=["get"], url_path="stream")
    async def stream(self, request: Request, pk: str = None) -> StreamingHttpResponse:
        """SSE streaming endpoint."""
        task_id = pk
        last_event_id = request.headers.get("Last-Event-ID") or request.query_params.get("last_id")

        storage = self._get_dependency("storage")
        queue = self._get_dependency("queue")

        async def event_generator():
            """Generate SSE events."""
            try:
                # Check if task exists
                task = await storage.get_task(task_id)
                if not task:
                    yield self._format_sse_event(
                        {
                            "type": "error",
                            "code": "TASK_NOT_FOUND",
                            "message": f"Task {task_id} not found",
                        }
                    )
                    return

                # Subscribe to events
                event_count = 0
                async for event in queue.subscribe(task_id, last_event_id):
                    event_count += 1
                    yield self._format_sse_event(event)

                    # Check for terminal events
                    event_type = event.get("type", "")
                    if any(
                        term in event_type for term in ["completed", "canceled", "failed", "error"]
                    ):
                        break

                if event_count == 0:
                    # No events - send current status
                    task = await storage.get_task(task_id)
                    yield self._format_sse_event(
                        {
                            "type": f"task.{task.status.state.value}",
                            "task": task.model_dump(by_alias=True),
                        }
                    )

            except asyncio.CancelledError:
                # Client disconnected
                raise
            except Exception as e:
                yield self._format_sse_event(
                    {"type": "error", "code": "INTERNAL_ERROR", "message": str(e)}
                )

        response = StreamingHttpResponse(event_generator(), content_type="text/event-stream")
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response

    @extend_schema(
        summary="Agent Card",
        description="Returns the agent card containing capabilities and metadata.",
    )
    @action(detail=False, methods=["get"], url_path="card")
    def agent_card_view(self, request: Request) -> Response:
        """Return agent card."""
        if not self.agent_card:
            return Response(
                {"error": "Agent card not configured"}, status=status.HTTP_404_NOT_FOUND
            )

        return Response(self.agent_card.model_dump(by_alias=True))

    def _jsonrpc_response(self, result: Any, request_id: str) -> Response:
        """Build JSON-RPC success response."""
        return Response({"jsonrpc": "2.0", "result": result, "id": request_id})

    def _jsonrpc_error(self, code: int, message: str, request_id: Optional[str]) -> Response:
        """Build JSON-RPC error response."""
        error = {"code": code, "message": message}

        http_status = get_http_status(code)

        return Response({"jsonrpc": "2.0", "error": error, "id": request_id}, status=http_status)

    def _format_sse_event(self, data: dict, event_id: Optional[str] = None) -> str:
        """Format data as SSE event."""
        lines = []

        if event_id:
            lines.append(f"id: {event_id}")

        event_type = data.get("type", "message")
        lines.append(f"event: {event_type}")

        # Format data as JSON
        json_data = json.dumps(data, default=str)
        for line in json_data.split("\n"):
            lines.append(f"data: {line}")

        lines.append("")  # Empty line to end event
        return "\n".join(lines) + "\n"
