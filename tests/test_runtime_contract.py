"""Regression tests for runtime contracts and public compatibility surfaces."""

import asyncio
import json

import pytest
from a2a.types import AgentCapabilities, AgentCard, AgentSkill, Message, TaskState, TaskStatus
from django.test import RequestFactory
from rest_framework import status

from a2a_drf.factories import create_a2a_viewset
from a2a_drf.queue.in_memory import InMemoryQueue
from a2a_drf.settings import A2ADrfSettings, load_backend_class
from a2a_drf.storage.in_memory import InMemoryTaskStorage
from a2a_drf.urls import create_a2a_router


class FastExecutor:
    async def execute(self, message):
        return Message(
            message_id="response-001",
            role="agent",
            parts=[{"type": "text", "text": "ok"}],
        )

    async def cancel(self):
        return None


class NeverCancelBackend:
    def __init__(self, storage):
        self.storage = storage

    async def submit_task(self, task, message, executor):
        return None

    async def cancel_task(self, task_id: str) -> bool:
        return False

    async def get_task_status(self, task_id: str):
        return None


def build_agent_card() -> AgentCard:
    return AgentCard(
        name="Contract Agent",
        description="Contract tests",
        url="http://test.local/agent/",
        version="1.0.0",
        capabilities=AgentCapabilities(streaming=True),
        default_input_modes=["text"],
        default_output_modes=["text"],
        skills=[AgentSkill(id="contract", name="Contract", description="Contract", tags=["test"])],
    )


@pytest.mark.asyncio
async def test_handle_tasks_send_accepts_minimal_message_shape():
    storage = InMemoryTaskStorage()
    queue = InMemoryQueue()
    viewset = create_a2a_viewset(
        agent_card=build_agent_card(),
        agent_executor=FastExecutor(),  # instance
        storage=storage,
        queue=queue,
    )
    view = viewset()

    response = await view._handle_tasks_send(
        {
            "id": "task-001",
            "message": {"role": "user", "parts": [{"type": "text", "text": "hello"}]},
        },
        "req-001",
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.data["result"]["id"] == "task-001"
    assert response.data["result"]["status"]["state"] == "submitted"

    # Backend execution is async; allow it to complete.
    await asyncio.sleep(0.05)
    task = await storage.get_task("task-001")
    assert task is not None
    assert task.status.state in {TaskState.working, TaskState.completed}


@pytest.mark.asyncio
async def test_handle_tasks_cancel_returns_conflict_for_terminal_tasks():
    storage = InMemoryTaskStorage()
    queue = InMemoryQueue()
    viewset = create_a2a_viewset(
        agent_card=build_agent_card(),
        agent_executor=FastExecutor(),
        storage=storage,
        queue=queue,
    )
    view = viewset()

    from a2a.types import Task

    task = Task(
        id="task-finished",
        context_id="ctx-finished",
        status=TaskStatus(state=TaskState.completed),
    )
    await storage.save_task(task)

    response = await view._handle_tasks_cancel({"id": "task-finished"}, "req-cancel")
    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.data["error"]["code"] == -32002


def test_rpc_invalid_json_returns_jsonrpc_parse_error():
    storage = InMemoryTaskStorage()
    queue = InMemoryQueue()
    viewset = create_a2a_viewset(
        agent_card=build_agent_card(),
        agent_executor=FastExecutor(),
        storage=storage,
        queue=queue,
    )

    request = RequestFactory().post("/rpc/", data="{", content_type="application/json")
    response = viewset.as_view({"post": "rpc"})(request)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"]["code"] == -32700


def test_factory_accepts_executor_class_and_new_drf_kwargs():
    viewset = create_a2a_viewset(
        agent_card=build_agent_card(),
        agent_executor=FastExecutor,  # class, not instance
        authentication_classes=[],
        permission_classes=[],
        throttle_classes=[],
    )
    assert viewset.agent_executor is not None
    assert isinstance(viewset.agent_executor, FastExecutor)


def test_settings_memory_shortcut_resolves_queue_backend():
    settings = A2ADrfSettings(QUEUE_BACKEND="memory")
    queue = settings.get_queue_backend()
    assert isinstance(queue, InMemoryQueue)
    assert hasattr(queue, "subscribe")


def test_load_backend_class_queue_shortcut():
    queue_cls = load_backend_class("memory", kind="queue")
    assert queue_cls is InMemoryQueue


def test_public_compat_imports_work():
    from a2a_drf.authentication import (
        BaseA2AAuthentication,
        BearerTokenAuthentication,
        MultiA2AAuthentication,
        OAuth2Authentication,
    )
    from a2a_drf.types import SendTaskRequest, SendTaskResponse

    assert BaseA2AAuthentication is not None
    assert MultiA2AAuthentication is not None
    assert BearerTokenAuthentication is not None
    assert OAuth2Authentication is not None
    assert SendTaskRequest is not None
    assert SendTaskResponse is not None


def test_router_wrapper_exposes_urls():
    viewset = create_a2a_viewset(agent_card=build_agent_card(), agent_executor=FastExecutor)
    router = create_a2a_router({"contract": viewset})
    assert hasattr(router, "urls")
    assert len(router.urls) == 1


def test_rpc_method_not_found_returns_jsonrpc_error_with_http_404():
    storage = InMemoryTaskStorage()
    queue = InMemoryQueue()
    viewset = create_a2a_viewset(
        agent_card=build_agent_card(),
        agent_executor=FastExecutor(),
        storage=storage,
        queue=queue,
    )

    request = RequestFactory().post(
        "/rpc/",
        data=json.dumps({"jsonrpc": "2.0", "method": "unknown/method", "id": "req-404"}),
        content_type="application/json",
    )
    response = viewset.as_view({"post": "rpc"})(request)

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.data["error"]["code"] == -32601


def test_message_stream_returns_sse_response():
    storage = InMemoryTaskStorage()
    queue = InMemoryQueue()
    viewset = create_a2a_viewset(
        agent_card=build_agent_card(),
        agent_executor=FastExecutor(),
        storage=storage,
        queue=queue,
    )

    payload = {
        "jsonrpc": "2.0",
        "method": "message/stream",
        "params": {"message": {"role": "user", "parts": [{"type": "text", "text": "hello"}]}},
        "id": "req-stream",
    }

    request = RequestFactory().post("/rpc/", data=json.dumps(payload), content_type="application/json")
    response = viewset.as_view({"post": "rpc"})(request)

    assert response.status_code == status.HTTP_200_OK
    assert response["Content-Type"].startswith("text/event-stream")


@pytest.mark.asyncio
async def test_cancel_does_not_force_canceled_state_when_backend_fails():
    storage = InMemoryTaskStorage()
    queue = InMemoryQueue()
    viewset = create_a2a_viewset(
        agent_card=build_agent_card(),
        agent_executor=FastExecutor(),
        storage=storage,
        queue=queue,
        backend=NeverCancelBackend(storage=storage),
    )
    view = viewset()

    from a2a.types import Task

    task = Task(
        id="task-running",
        context_id="ctx-running",
        status=TaskStatus(state=TaskState.working),
    )
    await storage.save_task(task)

    response = await view._handle_tasks_cancel({"id": "task-running"}, "req-cancel-fail")
    assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
    assert response.data["error"]["code"] == -32603

    refreshed = await storage.get_task("task-running")
    assert refreshed is not None
    assert refreshed.status.state == TaskState.working
