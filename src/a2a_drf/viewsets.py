"""Main A2A ViewSet for Django REST Framework.

Uses a2a-sdk pydantic types for automatic validation.
"""

import json
import asyncio
from typing import Any, Dict, Optional

from django.http import StreamingHttpResponse
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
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
)

from a2a_drf.jsonrpc import (
    build_json_rpc_response,
    build_json_rpc_error,
    ERROR_TASK_NOT_FOUND,
)


class A2AViewSet(viewsets.ViewSet):
    """Production-ready A2A protocol ViewSet.

    Attributes:
        agent_card: AgentCard instance defining agent capabilities.
        storage: TaskStorage backend for persisting tasks.
        queue: EventQueue backend for streaming events.
        backend: TaskBackend for executing tasks.
        agent_executor: AgentExecutor instance that processes messages.
    """

    agent_card: Optional[AgentCard] = None
    storage: Optional[Any] = None
    queue: Optional[Any] = None
    backend: Optional[Any] = None
    agent_executor: Optional[Any] = None

    authentication_classes = []
    permission_classes = []
    throttle_classes = []

    @action(detail=False, methods=["post"], url_path="rpc")
    async def rpc(self, request: Request) -> Response:
        """Handle JSON-RPC requests."""
        try:
            data = json.loads(request.body.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            return Response(
                build_json_rpc_error(-32700, f"Invalid JSON: {e}"),
                status=status.HTTP_400_BAD_REQUEST,
            )

        method = data.get("method")
        params = data.get("params", {})
        request_id = data.get("id")

        handlers = {
            "tasks/send": self._handle_tasks_send,
            "tasks/get": self._handle_tasks_get,
            "tasks/cancel": self._handle_tasks_cancel,
        }

        handler = handlers.get(method)
        if not handler:
            return Response(
                build_json_rpc_error(-32601, f"Method not found: {method}", request_id),
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            return await handler(params, request_id)
        except Exception as e:
            return Response(
                build_json_rpc_error(-32603, str(e), request_id),
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    async def _handle_tasks_send(self, params: Dict, request_id: Optional[str]) -> Response:
        """Handle tasks/send method."""
        try:
            request = SendTaskRequest.model_validate(params)
        except ValidationError as e:
            return Response(
                build_json_rpc_error(-32602, f"Invalid params: {e}", request_id),
                status=status.HTTP_400_BAD_REQUEST,
            )

        task = Task(
            id=request.id,
            status=TaskStatus(state=TaskState.SUBMITTED),
            session_id=request.sessionId,
            metadata=request.metadata or {},
        )

        await self.storage.save_task(task)
        await self.backend.submit_task(task, request.message, self.agent_executor)

        return Response(
            build_json_rpc_response(task.model_dump(by_alias=True), request_id),
            status=status.HTTP_200_OK,
        )

    async def _handle_tasks_get(self, params: Dict, request_id: Optional[str]) -> Response:
        """Handle tasks/get method."""
        try:
            request = GetTaskRequest.model_validate(params)
        except ValidationError as e:
            return Response(
                build_json_rpc_error(-32602, f"Invalid params: {e}", request_id),
                status=status.HTTP_400_BAD_REQUEST,
            )

        task = await self.storage.get_task(request.id)

        if not task:
            return Response(
                build_json_rpc_error(
                    ERROR_TASK_NOT_FOUND, f"Task {request.id} not found", request_id
                ),
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(
            build_json_rpc_response(task.model_dump(by_alias=True), request_id),
            status=status.HTTP_200_OK,
        )

    async def _handle_tasks_cancel(self, params: Dict, request_id: Optional[str]) -> Response:
        """Handle tasks/cancel method."""
        try:
            request = CancelTaskRequest.model_validate(params)
        except ValidationError as e:
            return Response(
                build_json_rpc_error(-32602, f"Invalid params: {e}", request_id),
                status=status.HTTP_400_BAD_REQUEST,
            )

        task = await self.storage.get_task(request.id)
        if not task:
            return Response(
                build_json_rpc_error(
                    ERROR_TASK_NOT_FOUND, f"Task {request.id} not found", request_id
                ),
                status=status.HTTP_404_NOT_FOUND,
            )

        await self.backend.cancel_task(request.id)
        await self.storage.update_task_status(request.id, TaskStatus(state=TaskState.CANCELED))

        task = await self.storage.get_task(request.id)

        return Response(
            build_json_rpc_response(task.model_dump(by_alias=True), request_id),
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["get"], url_path="stream")
    async def stream(self, request: Request, pk: str = None) -> StreamingHttpResponse:
        """SSE streaming endpoint."""
        task_id = pk
        last_event_id = request.headers.get("Last-Event-ID") or request.query_params.get("last_id")

        async def event_generator():
            try:
                task = await self.storage.get_task(task_id)
                if not task:
                    yield self._format_sse_event(
                        {
                            "type": "error",
                            "code": "TASK_NOT_FOUND",
                            "message": f"Task {task_id} not found",
                        }
                    )
                    return

                event_count = 0
                async for event in self.queue.subscribe(task_id, last_event_id):
                    event_count += 1
                    yield self._format_sse_event(event)

                    if any(
                        term in event.get("type", "")
                        for term in ["completed", "canceled", "failed", "error"]
                    ):
                        break

                if event_count == 0:
                    task = await self.storage.get_task(task_id)
                    yield self._format_sse_event(
                        {
                            "type": f"task.{task.status.state.value}",
                            "task": task.model_dump(by_alias=True),
                        }
                    )

            except asyncio.CancelledError:
                raise
            except Exception as e:
                yield self._format_sse_event(
                    {"type": "error", "code": "INTERNAL_ERROR", "message": str(e)}
                )

        response = StreamingHttpResponse(event_generator(), content_type="text/event-stream")
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response

    @action(detail=False, methods=["get"], url_path="card")
    def agent_card_view(self, request: Request) -> Response:
        """Return agent card."""
        if not self.agent_card:
            return Response(
                {"error": "Agent card not configured"}, status=status.HTTP_404_NOT_FOUND
            )
        return Response(self.agent_card.model_dump(by_alias=True))

    def _format_sse_event(self, data: Dict, event_id: Optional[str] = None) -> str:
        """Format data as SSE event."""
        lines = []
        if event_id:
            lines.append(f"id: {event_id}")
        lines.append(f"event: {data.get('type', 'message')}")
        json_data = json.dumps(data, default=str)
        for line in json_data.split("\n"):
            lines.append(f"data: {line}")
        lines.append("")
        return "\n".join(lines) + "\n"
