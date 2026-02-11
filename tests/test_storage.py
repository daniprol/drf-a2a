"""Tests for in-memory storage backends."""

import asyncio

import pytest
from a2a.types import Artifact, Task, TaskState, TaskStatus

from a2a_drf.queue.in_memory import InMemoryQueue
from a2a_drf.storage.django import A2ATaskModel
from a2a_drf.storage.in_memory import InMemoryEventStorage, InMemoryTaskStorage


@pytest.fixture
def task_storage():
    """Create task storage."""
    return InMemoryTaskStorage()


@pytest.fixture
def event_storage():
    """Create event storage."""
    return InMemoryEventStorage()


class TestInMemoryTaskStorage:
    """Test InMemoryTaskStorage."""

    async def test_save_and_get_task(self, task_storage):
        """Test saving and retrieving a task."""
        task = Task(
            id="test-task-001",
            context_id="test-context",
            status=TaskStatus(state=TaskState("submitted")),
        )

        await task_storage.save_task(task)
        retrieved = await task_storage.get_task("test-task-001")

        assert retrieved is not None
        assert retrieved.id == "test-task-001"
        assert retrieved.status.state == TaskState("submitted")

    async def test_get_nonexistent_task(self, task_storage):
        """Test getting a nonexistent task returns None."""
        result = await task_storage.get_task("nonexistent")
        assert result is None

    async def test_update_task_status(self, task_storage):
        """Test updating task status."""
        task = Task(
            id="test-task-002",
            context_id="test-context",
            status=TaskStatus(state=TaskState("submitted")),
        )
        await task_storage.save_task(task)

        await task_storage.update_task_status(
            "test-task-002", TaskStatus(state=TaskState("working"))
        )

        updated = await task_storage.get_task("test-task-002")
        assert updated.status.state == TaskState("working")

    async def test_add_artifact(self, task_storage):
        """Test adding artifact to task."""
        task = Task(
            id="test-task-003",
            context_id="test-context",
            status=TaskStatus(state=TaskState("working")),
            artifacts=[],
        )
        await task_storage.save_task(task)

        artifact = Artifact(
            artifact_id="artifact-001",
            parts=[{"type": "text", "text": "Result"}],
        )

        await task_storage.add_artifact("test-task-003", artifact)

        updated = await task_storage.get_task("test-task-003")
        assert len(updated.artifacts) == 1
        assert updated.artifacts[0].artifact_id == "artifact-001"

    async def test_list_tasks(self, task_storage):
        """Test listing tasks."""
        for i in range(5):
            task = Task(
                id=f"test-task-{i:03d}",
                context_id="test-context",
                status=TaskStatus(state=TaskState("submitted")),
            )
            await task_storage.save_task(task)

        tasks = await task_storage.list_tasks()
        assert len(tasks) == 5

    async def test_list_tasks_with_context(self, task_storage):
        """Test listing tasks filtered by context."""
        task1 = Task(
            id="task-1",
            context_id="context-a",
            status=TaskStatus(state=TaskState("submitted")),
        )
        task2 = Task(
            id="task-2",
            context_id="context-b",
            status=TaskStatus(state=TaskState("submitted")),
        )
        task3 = Task(
            id="task-3",
            context_id="context-a",
            status=TaskStatus(state=TaskState("submitted")),
        )

        await task_storage.save_task(task1)
        await task_storage.save_task(task2)
        await task_storage.save_task(task3)

        tasks = await task_storage.list_tasks(context_id="context-a")
        assert len(tasks) == 2

    async def test_delete_task(self, task_storage):
        """Test deleting a task."""
        task = Task(
            id="task-to-delete",
            context_id="test-context",
            status=TaskStatus(state=TaskState("submitted")),
        )
        await task_storage.save_task(task)

        result = await task_storage.delete_task("task-to-delete")
        assert result is True

        retrieved = await task_storage.get_task("task-to-delete")
        assert retrieved is None

    async def test_clear(self, task_storage):
        """Test clearing all tasks."""
        for i in range(3):
            task = Task(
                id=f"task-{i}",
                context_id="test-context",
                status=TaskStatus(state=TaskState("submitted")),
            )
            await task_storage.save_task(task)

        task_storage.clear()

        tasks = await task_storage.list_tasks()
        assert len(tasks) == 0


class TestInMemoryEventStorage:
    """Test InMemoryEventStorage."""

    async def test_save_event(self, event_storage):
        """Test saving an event."""
        event = {"type": "task.submitted", "taskId": "task-001"}
        event_id = await event_storage.save_event("task-001", event)

        assert event_id is not None
        assert event_id == "1"

    async def test_get_events_for_task(self, event_storage):
        """Test getting events for a task."""
        for i in range(3):
            event = {"type": f"event-{i}", "data": i}
            await event_storage.save_event("task-001", event)

        events = await event_storage.get_events_for_task("task-001")
        assert len(events) == 3

    async def test_get_events_since(self, event_storage):
        """Test getting events since a specific ID."""
        for i in range(5):
            event = {"type": f"event-{i}", "data": i}
            await event_storage.save_event("task-001", event)

        events = []
        async for event in event_storage.get_events_since("task-001", "2"):
            events.append(event)

        assert len(events) == 3

    async def test_delete_events_for_task(self, event_storage):
        """Test deleting all events for a task."""
        for i in range(3):
            event = {"type": f"event-{i}"}
            await event_storage.save_event("task-001", event)

        count = await event_storage.delete_events_for_task("task-001")
        assert count == 3

        events = await event_storage.get_events_for_task("task-001")
        assert len(events) == 0

    async def test_clear(self, event_storage):
        """Test clearing all events."""
        for i in range(3):
            event = {"type": f"event-{i}"}
            await event_storage.save_event("task-001", event)

        event_storage.clear()

        events = await event_storage.get_events_for_task("task-001")
        assert len(events) == 0

    async def test_cleanup_old_events_does_not_deadlock(self, event_storage):
        """Test cleanup can run under lock without deadlocking."""
        for i in range(3):
            await event_storage.save_event("task-001", {"type": f"event-{i}"})

        deleted = await asyncio.wait_for(event_storage.cleanup_old_events(), timeout=1.0)
        assert deleted == 3

    async def test_get_events_since_uses_numeric_ordering(self, event_storage):
        """Test event ordering compares numeric ids, not lexicographic strings."""
        for i in range(10):
            await event_storage.save_event("task-001", {"type": f"event-{i}"})

        events = []
        async for event in event_storage.get_events_since("task-001", "9"):
            events.append(event)

        assert len(events) == 1
        assert events[0]["_event_id"] == "10"


@pytest.mark.asyncio
async def test_in_memory_queue_replay_uses_event_id():
    queue = InMemoryQueue()
    await queue.publish("task-1", {"type": "task.submitted"})
    await queue.publish("task-1", {"type": "task.working"})

    events = []
    async for event in queue.subscribe("task-1", last_event_id="1"):
        events.append(event)
        break

    assert len(events) == 1
    assert events[0]["type"] == "task.working"
    assert events[0]["_event_id"] == "2"


@pytest.mark.django_db
def test_django_task_model_to_task_has_context_id_fallback():
    model = A2ATaskModel.objects.create(
        task_id="task-no-context",
        context_id=None,
        status_state="submitted",
        status_message=None,
        history=[],
        metadata={},
        artifacts=[],
    )

    task = model.to_task()
    assert task.context_id == "task-no-context"
