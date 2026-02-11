"""Tests for asyncio backend."""

import pytest
import asyncio
from a2a.types import Task, TaskStatus, TaskState, Message
from a2a_drf.storage.in_memory import InMemoryTaskStorage
from a2a_drf.backend.asyncio import AsyncioTaskBackend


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
        """Test backend can be initialized with storage."""
        storage = InMemoryTaskStorage()
        backend = AsyncioTaskBackend(storage=storage)
        assert backend.storage is storage
        assert backend.executor is None

    def test_backend_with_executor(self):
        """Test backend can be initialized with custom executor."""
        storage = InMemoryTaskStorage()
        executor = MockExecutor()
        backend = AsyncioTaskBackend(storage=storage, executor=executor)
        assert backend.executor is executor


@pytest.mark.asyncio
async def test_task_execution():
    """Test that tasks can be executed."""
    storage = InMemoryTaskStorage()
    backend = AsyncioTaskBackend(storage=storage)
    executor = MockExecutor()

    task = Task(
        id="task-001",
        context_id="test-context",
        status=TaskStatus(state=TaskState("submitted")),
    )
    message = Message(
        message_id="msg-001",
        role="user",
        parts=[{"type": "text", "text": "Hello"}],
    )

    await backend.submit_task(task, message, executor)

    import asyncio

    await asyncio.sleep(1.0)

    stored = await storage.get_task("task-001")
    assert stored is not None


@pytest.mark.asyncio
async def test_cancel_nonexistent():
    """Test canceling nonexistent task."""
    storage = InMemoryTaskStorage()
    backend = AsyncioTaskBackend(storage=storage)

    result = await backend.cancel_task("nonexistent")
    assert result is False


@pytest.mark.asyncio
async def test_get_nonexistent_status():
    """Test getting status of nonexistent task."""
    storage = InMemoryTaskStorage()
    backend = AsyncioTaskBackend(storage=storage)

    result = await backend.get_task_status("nonexistent")
    assert result is None
