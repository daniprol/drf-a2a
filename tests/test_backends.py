"""Tests for task backends."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
from a2a.types import Message, Task, TaskState, TaskStatus

from a2a_drf.backend.asyncio import AsyncioTaskBackend
from a2a_drf.storage.in_memory import InMemoryTaskStorage


class MockExecutor:
    """Mock executor that returns a response."""

    def __init__(self, response_text="Hello!"):
        self.response_text = response_text

    async def execute(self, message):
        return Message(
            message_id="response-001",
            role="agent",
            parts=[{"type": "text", "text": self.response_text}],
        )


class TestAsyncioTaskBackend:
    """Test AsyncioTaskBackend."""

    def test_backend_initialization(self):
        storage = InMemoryTaskStorage()
        backend = AsyncioTaskBackend(storage=storage)
        assert backend.storage is storage
        assert backend.executor is None

    def test_backend_with_executor(self):
        storage = InMemoryTaskStorage()
        executor = MockExecutor()
        backend = AsyncioTaskBackend(storage=storage, executor=executor)
        assert backend.executor is executor


@pytest.mark.asyncio
async def test_task_execution():
    storage = InMemoryTaskStorage()
    backend = AsyncioTaskBackend(storage=storage)
    executor = MockExecutor()

    task = Task(
        id="task-001",
        context_id="test-context",
        status=TaskStatus(state=TaskState.submitted),
    )
    message = Message(
        message_id="msg-001",
        role="user",
        parts=[{"type": "text", "text": "Hello"}],
    )

    await backend.submit_task(task, message, executor)
    await asyncio.sleep(0.2)

    stored = await storage.get_task("task-001")
    assert stored is not None


@pytest.mark.asyncio
async def test_cancel_nonexistent():
    storage = InMemoryTaskStorage()
    backend = AsyncioTaskBackend(storage=storage)

    result = await backend.cancel_task("nonexistent")
    assert result is False


@pytest.mark.asyncio
async def test_get_nonexistent_status():
    storage = InMemoryTaskStorage()
    backend = AsyncioTaskBackend(storage=storage)

    result = await backend.get_task_status("nonexistent")
    assert result is None


class _FakeDelayResult:
    def __init__(self, task_id: str):
        self.id = task_id


class _FakeRegisteredTask:
    def __init__(self):
        self.calls = []

    def delay(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return _FakeDelayResult("celery-001")


class _FakeCeleryApp:
    def __init__(self):
        self.registered = None
        self.results = {}

    def task(self, bind=True, name=None):
        def decorator(_fn):
            self.registered = _FakeRegisteredTask()
            return self.registered

        return decorator


class _FakeAsyncResult:
    def __init__(self, state: str):
        self.state = state
        self.revoked = False
        self.result = None
        self.traceback = None

    def revoke(self, terminate=True):
        self.revoked = True


@pytest.mark.asyncio
async def test_celery_backend_stores_celery_task_id_on_submit(monkeypatch):
    import a2a_drf.backend.celery as celery_backend

    monkeypatch.setattr(celery_backend, "CELERY_AVAILABLE", True)
    monkeypatch.setattr(celery_backend, "PENDING", "PENDING")
    monkeypatch.setattr(celery_backend, "STARTED", "STARTED")
    monkeypatch.setattr(celery_backend, "SUCCESS", "SUCCESS")
    monkeypatch.setattr(celery_backend, "FAILURE", "FAILURE")
    monkeypatch.setattr(celery_backend, "REVOKED", "REVOKED")

    app = _FakeCeleryApp()
    storage = InMemoryTaskStorage()

    async def fake_async_result(task_id, app=None):  # pragma: no cover - not used in this test
        return _FakeAsyncResult("PENDING")

    monkeypatch.setattr(celery_backend, "AsyncResult", lambda task_id, app=None: _FakeAsyncResult("PENDING"))

    backend = celery_backend.CeleryTaskBackend(storage=storage, celery_app=app, use_result_backend=False)

    task = Task(id="task-celery", context_id="ctx", status=TaskStatus(state=TaskState.submitted))
    message = Message(message_id="m1", role="user", parts=[{"type": "text", "text": "hello"}])
    await backend.submit_task(task, message, MockExecutor())

    stored = await storage.get_task("task-celery")
    assert stored is not None
    assert stored.metadata is not None
    assert stored.metadata["_celery_task_id"] == "celery-001"


@pytest.mark.asyncio
async def test_celery_backend_status_and_cancel(monkeypatch):
    import a2a_drf.backend.celery as celery_backend

    monkeypatch.setattr(celery_backend, "CELERY_AVAILABLE", True)
    monkeypatch.setattr(celery_backend, "PENDING", "PENDING")
    monkeypatch.setattr(celery_backend, "STARTED", "STARTED")
    monkeypatch.setattr(celery_backend, "SUCCESS", "SUCCESS")
    monkeypatch.setattr(celery_backend, "FAILURE", "FAILURE")
    monkeypatch.setattr(celery_backend, "REVOKED", "REVOKED")

    app = _FakeCeleryApp()
    results = {"celery-001": _FakeAsyncResult("STARTED")}
    monkeypatch.setattr(celery_backend, "AsyncResult", lambda task_id, app=None: results[task_id])

    storage = InMemoryTaskStorage()
    task = Task(
        id="task-cancel",
        context_id="ctx",
        status=TaskStatus(state=TaskState.working),
        metadata={"_celery_task_id": "celery-001"},
    )
    await storage.save_task(task)

    backend = celery_backend.CeleryTaskBackend(storage=storage, celery_app=app, use_result_backend=False)

    current = await backend.get_task_status("task-cancel")
    assert current is not None
    assert current.state == TaskState.working

    cancelled = await backend.cancel_task("task-cancel")
    assert cancelled is True
    assert results["celery-001"].revoked is True

    updated = await storage.get_task("task-cancel")
    assert updated is not None
    assert updated.status.state == TaskState.canceled


class _FakeTemporalHandle:
    def __init__(self, status_name="RUNNING"):
        self._status_name = status_name
        self.cancelled = False

    async def describe(self):
        return SimpleNamespace(status=SimpleNamespace(name=self._status_name))

    async def cancel(self):
        self.cancelled = True


class _FakeTemporalClient:
    def __init__(self):
        self.started = []
        self.handles = {}

    async def start_workflow(self, workflow_name, **kwargs):
        self.started.append((workflow_name, kwargs))
        workflow_id = kwargs["id"]
        self.handles.setdefault(workflow_id, _FakeTemporalHandle("RUNNING"))

    def get_workflow_handle(self, workflow_id):
        return self.handles[workflow_id]


@pytest.mark.asyncio
async def test_temporal_backend_submit_and_status(monkeypatch):
    import a2a_drf.backend.temporal as temporal_backend

    monkeypatch.setattr(temporal_backend, "TEMPORAL_AVAILABLE", True)

    storage = InMemoryTaskStorage()
    client = _FakeTemporalClient()
    backend = temporal_backend.TemporalTaskBackend(storage=storage, client=client, workflow_id_reuse_policy=None)

    task = Task(id="task-temporal", context_id="ctx", status=TaskStatus(state=TaskState.submitted))
    message = Message(message_id="m2", role="user", parts=[{"type": "text", "text": "hello"}])

    await backend.submit_task(task, message, MockExecutor())

    stored = await storage.get_task("task-temporal")
    assert stored is not None
    assert stored.metadata is not None
    assert stored.metadata["_temporal_workflow_id"] == "task-temporal"

    status = await backend.get_task_status("task-temporal")
    assert status is not None
    assert status.state == TaskState.working


@pytest.mark.asyncio
async def test_temporal_backend_cancel_updates_status(monkeypatch):
    import a2a_drf.backend.temporal as temporal_backend

    monkeypatch.setattr(temporal_backend, "TEMPORAL_AVAILABLE", True)

    storage = InMemoryTaskStorage()
    client = _FakeTemporalClient()
    client.handles["wf-1"] = _FakeTemporalHandle("RUNNING")

    task = Task(
        id="task-temporal-cancel",
        context_id="ctx",
        status=TaskStatus(state=TaskState.working),
        metadata={"_temporal_workflow_id": "wf-1"},
    )
    await storage.save_task(task)

    backend = temporal_backend.TemporalTaskBackend(storage=storage, client=client)
    cancelled = await backend.cancel_task("task-temporal-cancel")

    assert cancelled is True
    assert client.handles["wf-1"].cancelled is True

    updated = await storage.get_task("task-temporal-cancel")
    assert updated is not None
    assert updated.status.state == TaskState.canceled
