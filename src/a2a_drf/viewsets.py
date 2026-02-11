"""Main A2A ViewSet for Django REST Framework."""

from __future__ import annotations

import asyncio
import json
from typing import Any, ClassVar
from uuid import uuid4

from a2a.types import (
    AgentCard,
    DeleteTaskPushNotificationConfigParams,
    GetTaskPushNotificationConfigParams,
    ListTaskPushNotificationConfigParams,
    Message,
    Task,
    TaskIdParams,
    TaskPushNotificationConfig,
    TaskQueryParams,
    TaskState,
    TaskStatus,
)
from asgiref.sync import async_to_sync
from django.http import StreamingHttpResponse
from pydantic import ValidationError
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from a2a_drf.jsonrpc import (
    ERROR_PUSH_NOTIFICATION_NOT_SUPPORTED,
    ERROR_TASK_NOT_CANCELABLE,
    ERROR_TASK_NOT_FOUND,
    ERROR_UNSUPPORTED_OPERATION,
    JSONRPC_INTERNAL_ERROR,
    JSONRPC_INVALID_PARAMS,
    JSONRPC_INVALID_REQUEST,
    JSONRPC_METHOD_NOT_FOUND,
    JSONRPC_PARSE_ERROR,
    build_json_rpc_error,
    build_json_rpc_response,
    parse_json_rpc_request,
)
from a2a_drf.notifications.service import (
    PushNotificationConfigNotFoundError,
    PushNotificationNotSupportedError,
    PushNotificationUnsupportedOperationError,
    PushNotificationValidationError,
)

TERMINAL_TASK_STATES = {
    TaskState.completed,
    TaskState.canceled,
    TaskState.failed,
    TaskState.rejected,
}


def _model_to_dict(value: Any) -> dict[str, Any]:
    """Convert pydantic-ish objects to a dict while tolerating custom classes."""
    if isinstance(value, dict):
        return value

    if hasattr(value, "model_dump"):
        try:
            return value.model_dump(by_alias=True, mode="json")
        except TypeError:
            return value.model_dump()

    if hasattr(value, "dict"):
        return value.dict()

    return dict(value)


class A2AViewSet(viewsets.ViewSet):
    """A2A protocol ViewSet."""

    agent_card: AgentCard | None = None
    storage: Any | None = None
    queue: Any | None = None
    backend: Any | None = None
    notification_service: Any | None = None
    agent_executor: Any | None = None

    authentication_classes: ClassVar[list[Any]] = []
    permission_classes: ClassVar[list[Any]] = []
    throttle_classes: ClassVar[list[Any]] = []

    @action(detail=False, methods=["post"], url_path="rpc")
    def rpc(self, request: Request) -> Response | StreamingHttpResponse:
        """Sync wrapper for DRF dispatch."""
        return async_to_sync(self._rpc_async)(request)

    async def _rpc_async(self, request: Request) -> Response | StreamingHttpResponse:
        """Handle JSON-RPC requests."""
        try:
            payload = parse_json_rpc_request(request.body)
        except ValueError as exc:
            message = str(exc)
            code = JSONRPC_PARSE_ERROR if message.startswith("Invalid JSON") else JSONRPC_INVALID_REQUEST
            return self._jsonrpc_error(code, message)

        method = payload.get("method")
        params = payload.get("params", {}) or {}
        request_id = payload.get("id")

        if not isinstance(params, dict):
            return self._jsonrpc_error(
                JSONRPC_INVALID_PARAMS,
                "Invalid params: must be an object",
                request_id,
            )

        handlers = {
            "tasks/send": self._handle_tasks_send,
            "message/send": self._handle_tasks_send,
            "tasks/sendSubscribe": self._handle_tasks_send_subscribe,
            "message/stream": self._handle_message_stream,
            "tasks/resubscribe": self._handle_tasks_resubscribe,
            "tasks/get": self._handle_tasks_get,
            "tasks/cancel": self._handle_tasks_cancel,
            "tasks/pushNotificationConfig/set": self._handle_tasks_set_push_notification_config,
            "tasks/pushNotificationConfig/get": self._handle_tasks_get_push_notification_config,
            "tasks/pushNotificationConfig/list": self._handle_tasks_list_push_notification_config,
            "tasks/pushNotificationConfig/delete": self._handle_tasks_delete_push_notification_config,
        }

        handler = handlers.get(method)
        if handler is None:
            return self._jsonrpc_error(
                JSONRPC_METHOD_NOT_FOUND,
                f"Method not found: {method}",
                request_id,
            )

        try:
            return await handler(params, request_id)
        except ValidationError as exc:
            return self._jsonrpc_error(
                JSONRPC_INVALID_PARAMS,
                f"Invalid params: {exc}",
                request_id,
            )
        except ValueError as exc:
            return self._jsonrpc_error(
                JSONRPC_INVALID_PARAMS,
                f"Invalid params: {exc}",
                request_id,
            )
        except Exception as exc:
            return self._jsonrpc_error(JSONRPC_INTERNAL_ERROR, str(exc), request_id)

    def _jsonrpc_success(self, result: Any, request_id: Any = None) -> Response:
        """Return a JSON-RPC success envelope with stable HTTP status."""
        return Response(
            build_json_rpc_response(result, request_id),
            status=status.HTTP_200_OK,
        )

    def _jsonrpc_error(self, code: int, message: str, request_id: Any = None, data: Any = None) -> Response:
        """Return a JSON-RPC error envelope with an HTTP status mapping."""
        status_code = self._http_status_for_jsonrpc_error(code)
        return Response(
            build_json_rpc_error(code, message, request_id, data=data),
            status=status_code,
        )

    @staticmethod
    def _http_status_for_jsonrpc_error(code: int) -> int:
        """Map JSON-RPC/A2A error codes to pragmatic HTTP status codes."""
        if code in {JSONRPC_PARSE_ERROR, JSONRPC_INVALID_REQUEST, JSONRPC_INVALID_PARAMS}:
            return status.HTTP_400_BAD_REQUEST
        if code in {JSONRPC_METHOD_NOT_FOUND, ERROR_TASK_NOT_FOUND}:
            return status.HTTP_404_NOT_FOUND
        if code == ERROR_TASK_NOT_CANCELABLE:
            return status.HTTP_409_CONFLICT
        if code == JSONRPC_INTERNAL_ERROR:
            return status.HTTP_500_INTERNAL_SERVER_ERROR
        if code in {ERROR_PUSH_NOTIFICATION_NOT_SUPPORTED, ERROR_UNSUPPORTED_OPERATION}:
            return status.HTTP_501_NOT_IMPLEMENTED
        return status.HTTP_400_BAD_REQUEST

    def _extract_task_id(self, params: dict[str, Any], message: Message) -> str:
        task_id = (
            params.get("id")
            or params.get("taskId")
            or params.get("task_id")
            or message.task_id
            or f"task-{uuid4().hex}"
        )
        return str(task_id)

    def _parse_message_from_params(self, params: dict[str, Any], task_id: str = "") -> Message:
        message_data = params.get("message")
        if not isinstance(message_data, dict):
            raise ValueError("'message' must be an object")

        # Developer-friendly defaults for omitted fields.
        message_data = dict(message_data)
        message_data.setdefault("messageId", f"msg-{uuid4().hex}")
        if task_id:
            message_data.setdefault("taskId", task_id)
        return Message.model_validate(message_data)

    def _agent_supports_push_notifications(self) -> bool:
        if self.agent_card is None or self.agent_card.capabilities is None:
            return False
        return bool(self.agent_card.capabilities.push_notifications)

    def _parse_inline_push_config(self, params: dict[str, Any], task_id: str) -> TaskPushNotificationConfig | None:
        configuration = params.get("configuration")
        if not isinstance(configuration, dict):
            return None

        raw_config = configuration.get("pushNotificationConfig")
        if raw_config is None:
            raw_config = configuration.get("push_notification_config")

        if raw_config is None:
            return None

        if not isinstance(raw_config, dict):
            raise ValueError("configuration.pushNotificationConfig must be an object")

        return TaskPushNotificationConfig.model_validate(
            {
                "taskId": task_id,
                "pushNotificationConfig": raw_config,
            }
        )

    def _jsonrpc_push_error(self, exc: Exception, request_id: Any) -> Response:
        if isinstance(exc, PushNotificationNotSupportedError):
            return self._jsonrpc_error(
                ERROR_PUSH_NOTIFICATION_NOT_SUPPORTED,
                str(exc),
                request_id,
            )

        if isinstance(exc, PushNotificationUnsupportedOperationError):
            return self._jsonrpc_error(
                ERROR_UNSUPPORTED_OPERATION,
                str(exc),
                request_id,
            )

        if isinstance(exc, PushNotificationValidationError):
            return self._jsonrpc_error(JSONRPC_INVALID_PARAMS, str(exc), request_id)

        if isinstance(exc, (PushNotificationConfigNotFoundError, LookupError)):
            return self._jsonrpc_error(ERROR_TASK_NOT_FOUND, str(exc), request_id)

        return self._jsonrpc_error(JSONRPC_INTERNAL_ERROR, str(exc), request_id)

    async def _handle_tasks_send(self, params: dict[str, Any], request_id: Any) -> Response:
        """Handle `tasks/send` and `message/send`."""
        draft_message = self._parse_message_from_params(params)
        task_id = self._extract_task_id(params, draft_message)
        message = self._parse_message_from_params(params, task_id=task_id)
        inline_push_config = self._parse_inline_push_config(params, task_id)

        if inline_push_config is not None:
            if self.notification_service is None:
                return self._jsonrpc_error(
                    ERROR_UNSUPPORTED_OPERATION,
                    "Push notification config store is not configured",
                    request_id,
                )
            try:
                inline_push_config = (
                    await self.notification_service.validate_task_push_notification_config(
                        inline_push_config,
                        agent_card=self.agent_card,
                    )
                )
            except Exception as exc:
                return self._jsonrpc_push_error(exc, request_id)

        if message.task_id and str(message.task_id) != task_id:
            raise ValueError("message.taskId does not match params.id")

        existing = await self.storage.get_task(task_id)
        if existing is not None:
            raise ValueError(f"Task {task_id} already exists")

        context_id = params.get("contextId") or params.get("context_id") or message.context_id or task_id
        metadata = params.get("metadata") or {}

        message = message.model_copy(update={"task_id": task_id, "context_id": str(context_id)})

        task = Task(
            id=task_id,
            context_id=str(context_id),
            status=TaskStatus(state=TaskState.submitted),
            history=[message],
            metadata=metadata,
        )

        await self.storage.save_task(task)

        if inline_push_config is not None:
            try:
                await self.notification_service.set_task_push_notification_config(
                    inline_push_config,
                    agent_card=self.agent_card,
                )
            except Exception as exc:
                return self._jsonrpc_push_error(exc, request_id)

        if self.queue is not None:
            await self.queue.publish(
                task_id,
                {
                    "type": "task.submitted",
                    "taskId": task_id,
                    "task": _model_to_dict(task),
                },
            )

        await self.backend.submit_task(task, message, self.agent_executor)
        return self._jsonrpc_success(_model_to_dict(task), request_id)

    async def _handle_tasks_send_subscribe(self, params: dict[str, Any], request_id: Any) -> Response:
        """Handle submit-and-subscribe workflow returning stream URL."""
        send_response = await self._handle_tasks_send(params, request_id)
        if send_response.status_code != status.HTTP_200_OK or "result" not in send_response.data:
            return send_response

        task_data = send_response.data["result"]
        return self._jsonrpc_success(
            {
                "task": task_data,
                "streamUrl": f"{task_data['id']}/stream/",
            },
            request_id,
        )

    async def _handle_message_stream(self, params: dict[str, Any], request_id: Any) -> StreamingHttpResponse:
        """Handle `message/stream` by submitting then streaming task events."""
        send_response = await self._handle_tasks_send(params, request_id)
        if send_response.status_code != status.HTTP_200_OK or "result" not in send_response.data:
            return send_response

        task_data = send_response.data["result"]
        task_id = str(task_data["id"])

        # Start stream from the beginning so the client receives the submitted event.
        return await self._stream_task(
            task_id,
            last_event_id="0",
            request_id=request_id,
            wrap_jsonrpc=True,
        )

    async def _handle_tasks_resubscribe(self, params: dict[str, Any], request_id: Any) -> StreamingHttpResponse:
        """Handle `tasks/resubscribe` to reattach to a stream."""
        request = TaskIdParams.model_validate(params)
        last_event_id = (
            params.get("lastEventId")
            or params.get("last_event_id")
            or params.get("last_id")
            or None
        )
        return await self._stream_task(
            request.id,
            last_event_id=last_event_id,
            request_id=request_id,
            wrap_jsonrpc=True,
        )

    async def _handle_tasks_get(self, params: dict[str, Any], request_id: Any) -> Response:
        """Handle `tasks/get`."""
        query = TaskQueryParams.model_validate(params)
        task = await self.storage.get_task(query.id)
        if task is None:
            return self._jsonrpc_error(
                ERROR_TASK_NOT_FOUND,
                f"Task {query.id} not found",
                request_id,
            )

        backend_status = await self.backend.get_task_status(query.id)
        if backend_status and backend_status != task.status:
            await self.storage.update_task_status(query.id, backend_status)
            task = await self.storage.get_task(query.id)

        if task is None:
            return self._jsonrpc_error(
                ERROR_TASK_NOT_FOUND,
                f"Task {query.id} not found",
                request_id,
            )

        if query.history_length is not None and task.history is not None:
            history_length = max(0, int(query.history_length))
            task = task.model_copy(update={"history": task.history[-history_length:]})

        return self._jsonrpc_success(_model_to_dict(task), request_id)

    async def _handle_tasks_cancel(self, params: dict[str, Any], request_id: Any) -> Response:
        """Handle `tasks/cancel` without forcing false terminal state."""
        request = TaskIdParams.model_validate(params)

        task = await self.storage.get_task(request.id)
        if task is None:
            return self._jsonrpc_error(
                ERROR_TASK_NOT_FOUND,
                f"Task {request.id} not found",
                request_id,
            )

        if task.status.state in TERMINAL_TASK_STATES:
            return self._jsonrpc_error(
                ERROR_TASK_NOT_CANCELABLE,
                f"Task {request.id} is not cancelable from state '{task.status.state.value}'",
                request_id,
            )

        cancelled = await self.backend.cancel_task(request.id)

        refreshed = await self.storage.get_task(request.id)
        if refreshed is None:
            return self._jsonrpc_error(
                ERROR_TASK_NOT_FOUND,
                f"Task {request.id} not found",
                request_id,
            )

        if not cancelled:
            if refreshed.status.state in TERMINAL_TASK_STATES:
                return self._jsonrpc_error(
                    ERROR_TASK_NOT_CANCELABLE,
                    f"Task {request.id} is not cancelable from state '{refreshed.status.state.value}'",
                    request_id,
                )
            return self._jsonrpc_error(
                JSONRPC_INTERNAL_ERROR,
                f"Task {request.id} cancellation failed",
                request_id,
            )

        return self._jsonrpc_success(_model_to_dict(refreshed), request_id)

    async def _handle_tasks_set_push_notification_config(
        self,
        params: dict[str, Any],
        request_id: Any,
    ) -> Response:
        """Handle `tasks/pushNotificationConfig/set`."""
        if self.notification_service is None:
            return self._jsonrpc_error(
                ERROR_UNSUPPORTED_OPERATION,
                "Push notification config store is not configured",
                request_id,
            )

        request = TaskPushNotificationConfig.model_validate(params)
        try:
            config = await self.notification_service.set_task_push_notification_config(
                request,
                agent_card=self.agent_card,
            )
        except Exception as exc:
            return self._jsonrpc_push_error(exc, request_id)

        return self._jsonrpc_success(_model_to_dict(config), request_id)

    async def _handle_tasks_get_push_notification_config(
        self,
        params: dict[str, Any],
        request_id: Any,
    ) -> Response:
        """Handle `tasks/pushNotificationConfig/get`."""
        if self.notification_service is None:
            return self._jsonrpc_error(
                ERROR_UNSUPPORTED_OPERATION,
                "Push notification config store is not configured",
                request_id,
            )

        request = GetTaskPushNotificationConfigParams.model_validate(params)
        try:
            config = await self.notification_service.get_task_push_notification_config(
                task_id=request.id,
                config_id=request.push_notification_config_id,
                agent_card=self.agent_card,
            )
        except Exception as exc:
            return self._jsonrpc_push_error(exc, request_id)

        return self._jsonrpc_success(_model_to_dict(config), request_id)

    async def _handle_tasks_list_push_notification_config(
        self,
        params: dict[str, Any],
        request_id: Any,
    ) -> Response:
        """Handle `tasks/pushNotificationConfig/list`."""
        if self.notification_service is None:
            return self._jsonrpc_error(
                ERROR_UNSUPPORTED_OPERATION,
                "Push notification config store is not configured",
                request_id,
            )

        request = ListTaskPushNotificationConfigParams.model_validate(params)
        try:
            configs = await self.notification_service.list_task_push_notification_configs(
                task_id=request.id,
                agent_card=self.agent_card,
            )
        except Exception as exc:
            return self._jsonrpc_push_error(exc, request_id)

        return self._jsonrpc_success([_model_to_dict(item) for item in configs], request_id)

    async def _handle_tasks_delete_push_notification_config(
        self,
        params: dict[str, Any],
        request_id: Any,
    ) -> Response:
        """Handle `tasks/pushNotificationConfig/delete`."""
        if self.notification_service is None:
            return self._jsonrpc_error(
                ERROR_UNSUPPORTED_OPERATION,
                "Push notification config store is not configured",
                request_id,
            )

        request = DeleteTaskPushNotificationConfigParams.model_validate(params)
        try:
            await self.notification_service.delete_task_push_notification_config(
                task_id=request.id,
                config_id=request.push_notification_config_id,
                agent_card=self.agent_card,
            )
        except Exception as exc:
            return self._jsonrpc_push_error(exc, request_id)

        return self._jsonrpc_success(None, request_id)

    @action(detail=True, methods=["get"], url_path="stream")
    def stream(self, request: Request, pk: str | None = None) -> StreamingHttpResponse:
        """Sync wrapper for DRF dispatch."""
        return async_to_sync(self._stream_async)(request, pk)

    async def _stream_async(self, request: Request, pk: str | None = None) -> StreamingHttpResponse:
        """SSE streaming endpoint."""
        last_event_id = request.headers.get("Last-Event-ID") or request.query_params.get("last_id")
        return await self._stream_task(
            task_id=str(pk),
            last_event_id=last_event_id,
            request_id=None,
            wrap_jsonrpc=False,
        )

    async def _stream_task(
        self,
        task_id: str,
        last_event_id: str | None,
        request_id: Any,
        wrap_jsonrpc: bool,
    ) -> StreamingHttpResponse:
        """Build an SSE response for task events."""

        async def event_generator():
            try:
                task = await self.storage.get_task(task_id)
                if task is None:
                    yield self._format_sse_event(
                        {
                            "type": "error",
                            "code": "TASK_NOT_FOUND",
                            "message": f"Task {task_id} not found",
                        }
                    )
                    return

                if self.queue is None or not hasattr(self.queue, "subscribe"):
                    yield self._format_sse_event(
                        {
                            "type": "error",
                            "code": "QUEUE_NOT_CONFIGURED",
                            "message": "Event queue is not configured for streaming",
                        }
                    )
                    return

                event_count = 0
                subscribe_args = (task_id, last_event_id)

                try:
                    stream_iter = self.queue.subscribe(*subscribe_args)
                except ValueError:
                    stream_iter = self.queue.subscribe(task_id, None)

                async for event in stream_iter:
                    event_count += 1
                    event_data = _model_to_dict(event)
                    event_id = event_data.get("_event_id") or event_data.get("_id")

                    payload: dict[str, Any]
                    if wrap_jsonrpc:
                        payload = build_json_rpc_response(event_data, request_id)
                    else:
                        payload = event_data

                    yield self._format_sse_event(payload, str(event_id) if event_id else None)

                    if self._is_terminal_event(event_data.get("type")):
                        break

                if event_count == 0:
                    refreshed = await self.storage.get_task(task_id)
                    if refreshed:
                        fallback_event = {
                            "type": f"task.{refreshed.status.state.value}",
                            "task": _model_to_dict(refreshed),
                        }
                        if wrap_jsonrpc:
                            yield self._format_sse_event(
                                build_json_rpc_response(fallback_event, request_id)
                            )
                        else:
                            yield self._format_sse_event(fallback_event)

            except asyncio.CancelledError:
                raise
            except Exception as exc:
                error_payload: dict[str, Any] = {
                    "type": "error",
                    "code": "INTERNAL_ERROR",
                    "message": str(exc),
                }
                if wrap_jsonrpc:
                    error_payload = build_json_rpc_response(error_payload, request_id)
                yield self._format_sse_event(error_payload)

        response = StreamingHttpResponse(event_generator(), content_type="text/event-stream")
        response["Cache-Control"] = "no-cache"
        response["Connection"] = "keep-alive"
        response["X-Accel-Buffering"] = "no"
        return response

    @staticmethod
    def _is_terminal_event(event_type: Any) -> bool:
        event_type_str = str(event_type or "")
        return any(term in event_type_str for term in ["completed", "canceled", "failed", "error"])

    @staticmethod
    def _stream_error_response(code: str, message: str) -> StreamingHttpResponse:
        async def event_generator():
            payload = {"type": "error", "code": code, "message": message}
            yield f"event: error\ndata: {json.dumps(payload)}\n\n"

        return StreamingHttpResponse(event_generator(), content_type="text/event-stream")

    @action(detail=False, methods=["get"], url_path="card")
    def agent_card_view(self, request: Request) -> Response:
        """Return agent card."""
        if not self.agent_card:
            return Response(
                {"error": "Agent card not configured"},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(_model_to_dict(self.agent_card))

    def _format_sse_event(self, data: dict[str, Any], event_id: str | None = None) -> str:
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
