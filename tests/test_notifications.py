"""Tests for push notification configuration and callback delivery."""

from __future__ import annotations

import asyncio

import pytest
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentSkill,
    Message,
    PushNotificationConfig,
    Task,
    TaskState,
    TaskStatus,
)
from rest_framework import status

from a2a_drf.backend.asyncio import AsyncioTaskBackend
from a2a_drf.factories import create_a2a_viewset
from a2a_drf.notifications.sender.httpx_async import HTTPXPushNotificationSender
from a2a_drf.notifications.service import PushNotificationService
from a2a_drf.notifications.store.in_memory import InMemoryPushNotificationConfigStore
from a2a_drf.queue.in_memory import InMemoryQueue
from a2a_drf.storage.in_memory import InMemoryTaskStorage


class FastExecutor:
    async def execute(self, message):
        return Message(
            message_id="response-001",
            role="agent",
            parts=[{"type": "text", "text": "ok"}],
        )

    async def cancel(self):
        return None


class CaptureSender:
    def __init__(self):
        self.tasks: list[Task] = []

    async def send_notification(self, task: Task) -> None:
        self.tasks.append(task.model_copy(deep=True))


def build_agent_card(push_notifications: bool = True) -> AgentCard:
    return AgentCard(
        name="Notification Agent",
        description="Notification tests",
        url="http://test.local/agent/",
        version="1.0.0",
        capabilities=AgentCapabilities(streaming=True, push_notifications=push_notifications),
        default_input_modes=["text"],
        default_output_modes=["text"],
        skills=[
            AgentSkill(
                id="notify",
                name="Notify",
                description="Notify",
                tags=["test"],
            )
        ],
    )


def create_notification_view(
    *,
    push_notifications: bool = True,
    notification_store=None,
    notification_sender=None,
):
    storage = InMemoryTaskStorage()
    queue = InMemoryQueue()
    backend = AsyncioTaskBackend(storage=storage, queue=queue)

    viewset = create_a2a_viewset(
        agent_card=build_agent_card(push_notifications=push_notifications),
        agent_executor=FastExecutor(),
        storage=storage,
        queue=queue,
        backend=backend,
        notification_store=notification_store,
        notification_sender=notification_sender,
    )
    return viewset()


@pytest.mark.asyncio
async def test_push_notification_config_crud_handlers():
    view = create_notification_view(
        notification_store=InMemoryPushNotificationConfigStore(),
        notification_sender=CaptureSender(),
    )

    send_response = await view._handle_tasks_send(
        {
            "id": "task-notify",
            "message": {"role": "user", "parts": [{"type": "text", "text": "hello"}]},
        },
        "req-send",
    )
    assert send_response.status_code == status.HTTP_200_OK

    set_response = await view._handle_tasks_set_push_notification_config(
        {
            "taskId": "task-notify",
            "pushNotificationConfig": {
                "id": "cfg-1",
                "url": "https://example.com/hook",
                "token": "tok-1",
            },
        },
        "req-set",
    )
    assert set_response.status_code == status.HTTP_200_OK
    assert set_response.data["result"]["pushNotificationConfig"]["id"] == "cfg-1"

    get_response = await view._handle_tasks_get_push_notification_config(
        {"id": "task-notify", "pushNotificationConfigId": "cfg-1"},
        "req-get",
    )
    assert get_response.status_code == status.HTTP_200_OK
    assert get_response.data["result"]["pushNotificationConfig"]["url"] == "https://example.com/hook"

    list_response = await view._handle_tasks_list_push_notification_config(
        {"id": "task-notify"},
        "req-list",
    )
    assert list_response.status_code == status.HTTP_200_OK
    assert len(list_response.data["result"]) == 1

    delete_response = await view._handle_tasks_delete_push_notification_config(
        {"id": "task-notify", "pushNotificationConfigId": "cfg-1"},
        "req-del",
    )
    assert delete_response.status_code == status.HTTP_200_OK
    assert delete_response.data["result"] is None

    missing_response = await view._handle_tasks_get_push_notification_config(
        {"id": "task-notify", "pushNotificationConfigId": "cfg-1"},
        "req-missing",
    )
    assert missing_response.status_code == status.HTTP_404_NOT_FOUND
    assert missing_response.data["error"]["code"] == -32001


@pytest.mark.asyncio
async def test_push_notification_config_requires_capability():
    view = create_notification_view(
        push_notifications=False,
        notification_store=InMemoryPushNotificationConfigStore(),
        notification_sender=CaptureSender(),
    )

    send_response = await view._handle_tasks_send(
        {
            "id": "task-capability",
            "message": {"role": "user", "parts": [{"type": "text", "text": "hello"}]},
        },
        "req-send",
    )
    assert send_response.status_code == status.HTTP_200_OK

    set_response = await view._handle_tasks_set_push_notification_config(
        {
            "taskId": "task-capability",
            "pushNotificationConfig": {"url": "https://example.com/hook"},
        },
        "req-set",
    )
    assert set_response.status_code == status.HTTP_501_NOT_IMPLEMENTED
    assert set_response.data["error"]["code"] == -32003


@pytest.mark.asyncio
async def test_push_notification_config_unsupported_operation():
    view = create_notification_view(
        push_notifications=True,
        notification_store=InMemoryPushNotificationConfigStore(),
        notification_sender=CaptureSender(),
    )
    view.notification_service = PushNotificationService(
        storage=view.storage,
        config_store=None,
        sender=None,
        enabled=True,
    )

    send_response = await view._handle_tasks_send(
        {
            "id": "task-unsupported",
            "message": {"role": "user", "parts": [{"type": "text", "text": "hello"}]},
        },
        "req-send",
    )
    assert send_response.status_code == status.HTTP_200_OK

    set_response = await view._handle_tasks_set_push_notification_config(
        {
            "taskId": "task-unsupported",
            "pushNotificationConfig": {"url": "https://example.com/hook"},
        },
        "req-set",
    )
    assert set_response.status_code == status.HTTP_501_NOT_IMPLEMENTED
    assert set_response.data["error"]["code"] == -32004


@pytest.mark.asyncio
async def test_tasks_send_inline_push_configuration_rejects_insecure_http_by_default():
    view = create_notification_view(
        notification_store=InMemoryPushNotificationConfigStore(),
        notification_sender=CaptureSender(),
    )

    response = await view._handle_tasks_send(
        {
            "id": "task-inline-http",
            "message": {"role": "user", "parts": [{"type": "text", "text": "hello"}]},
            "configuration": {
                "pushNotificationConfig": {
                    "id": "cfg-inline",
                    "url": "http://example.com/hook",
                }
            },
        },
        "req-inline",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"]["code"] == -32602

    task = await view.storage.get_task("task-inline-http")
    assert task is None


@pytest.mark.asyncio
async def test_tasks_send_inline_push_configuration_persists_and_triggers_callbacks():
    sender = CaptureSender()
    view = create_notification_view(
        notification_store=InMemoryPushNotificationConfigStore(),
        notification_sender=sender,
    )

    response = await view._handle_tasks_send(
        {
            "id": "task-inline-ok",
            "message": {"role": "user", "parts": [{"type": "text", "text": "hello"}]},
            "configuration": {
                "pushNotificationConfig": {
                    "id": "cfg-inline",
                    "url": "https://example.com/hook",
                    "token": "tok-inline",
                }
            },
        },
        "req-inline-ok",
    )
    assert response.status_code == status.HTTP_200_OK

    config_response = await view._handle_tasks_get_push_notification_config(
        {"id": "task-inline-ok", "pushNotificationConfigId": "cfg-inline"},
        "req-get-inline",
    )
    assert config_response.status_code == status.HTTP_200_OK

    await asyncio.sleep(0.15)
    assert any(task.id == "task-inline-ok" for task in sender.tasks)


class _FakeResponse:
    def __init__(self, status_code: int):
        self.status_code = status_code


class _FakeHTTPXClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    async def post(self, url, json, headers=None):
        self.calls.append({"url": url, "json": json, "headers": headers or {}})
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return _FakeResponse(result)


@pytest.mark.asyncio
async def test_httpx_notification_sender_retries_and_sets_token_header():
    store = InMemoryPushNotificationConfigStore()
    await store.set_info(
        "task-httpx",
        PushNotificationConfig(id="cfg", url="https://example.com/callback", token="tok-123"),
    )

    fake_client = _FakeHTTPXClient([500, 200])
    sender = HTTPXPushNotificationSender(
        config_store=store,
        client=fake_client,
        max_retries=2,
        retry_backoff_seconds=0.0,
        retry_jitter_seconds=0.0,
    )

    task = Task(
        id="task-httpx",
        context_id="ctx-httpx",
        status=TaskStatus(state=TaskState.completed),
    )
    await sender.send_notification(task)

    assert len(fake_client.calls) == 2
    assert fake_client.calls[0]["headers"]["X-A2A-Notification-Token"] == "tok-123"


class _FakeRegisteredTask:
    def __init__(self):
        self.calls = []

    def apply_async(self, kwargs=None, queue=None):
        self.calls.append((kwargs or {}, queue))


class _FakeCeleryApp:
    def __init__(self):
        self.registered_task = None
        self.task_kwargs = None

    def task(self, **kwargs):
        self.task_kwargs = kwargs

        def decorator(func):
            self.registered_task = _FakeRegisteredTask()
            return self.registered_task

        return decorator


@pytest.mark.asyncio
async def test_celery_notification_sender_enqueues_jobs(monkeypatch):
    import a2a_drf.notifications.sender.celery as celery_sender_module

    monkeypatch.setattr(celery_sender_module, "CELERY_AVAILABLE", True)

    store = InMemoryPushNotificationConfigStore()
    await store.set_info(
        "task-celery-notify",
        PushNotificationConfig(id="cfg-1", url="https://example.com/1", token="tok-1"),
    )
    await store.set_info(
        "task-celery-notify",
        PushNotificationConfig(id="cfg-2", url="https://example.com/2", token="tok-2"),
    )

    app = _FakeCeleryApp()
    sender = celery_sender_module.CeleryPushNotificationSender(
        config_store=store,
        celery_app=app,
        queue_name="notifications",
    )

    task = Task(
        id="task-celery-notify",
        context_id="ctx-celery",
        status=TaskStatus(state=TaskState.completed),
    )
    await sender.send_notification(task)

    assert app.registered_task is not None
    assert len(app.registered_task.calls) == 2
    assert app.registered_task.calls[0][1] == "notifications"
    assert app.registered_task.calls[0][0]["url"] == "https://example.com/1"
    assert app.registered_task.calls[1][0]["url"] == "https://example.com/2"
