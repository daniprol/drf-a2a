"""Tests for A2A-DRF viewsets."""

import pytest
from django.test import RequestFactory
from rest_framework import status
from a2a.types import AgentCard, AgentCapabilities, AgentSkill, Message

from a2a_drf.factories import create_a2a_viewset
from a2a_drf.storage.in_memory import InMemoryTaskStorage
from a2a_drf.queue.in_memory import InMemoryQueue
from a2a_drf.backend.asyncio import AsyncioTaskBackend


class MockExecutor:
    """Mock executor for testing."""

    async def execute(self, message):
        return Message(
            message_id="resp-001",
            role="agent",
            parts=[{"type": "text", "text": "Hello!"}],
        )

    async def cancel(self):
        pass


def get_test_agent_card():
    """Create a test agent card."""
    return AgentCard(
        name="Test Agent",
        description="A test agent",
        url="http://test.com/agent/",
        version="1.0.0",
        capabilities=AgentCapabilities(streaming=True),
        default_input_modes=["text"],
        default_output_modes=["text"],
        skills=[
            AgentSkill(
                id="test",
                name="Test Skill",
                description="A test skill",
                tags=["test"],
            )
        ],
    )


def create_test_viewset():
    """Create a test viewset."""
    agent_card = get_test_agent_card()
    storage = InMemoryTaskStorage()
    queue = InMemoryQueue()
    backend = AsyncioTaskBackend(storage=storage)

    return create_a2a_viewset(
        agent_card=agent_card,
        agent_executor=MockExecutor(),
        storage=storage,
        queue=queue,
        backend=backend,
    )


@pytest.mark.django_db
class TestA2AViewSet:
    """Test A2A ViewSet functionality."""

    def test_agent_card_endpoint(self):
        """Test agent card retrieval."""
        viewset = create_test_viewset()

        factory = RequestFactory()
        request = factory.get("/card/")

        response = viewset.as_view({"get": "agent_card_view"})(request)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["name"] == "Test Agent"

    def test_rpc_endpoint_exists(self):
        """Test that RPC endpoint exists."""
        viewset = create_test_viewset()

        factory = RequestFactory()
        request = factory.post(
            "/rpc/",
            data={
                "jsonrpc": "2.0",
                "method": "tasks/send",
                "params": {
                    "id": "task-001",
                    "message": {"role": "user", "parts": [{"type": "text", "text": "Hello"}]},
                },
                "id": "req-1",
            },
            content_type="application/json",
        )

        view_func = viewset.as_view({"post": "rpc"})
        assert view_func is not None

    def test_stream_endpoint_exists(self):
        """Test that stream endpoint exists."""
        viewset = create_test_viewset()

        view_func = viewset.as_view({"get": "stream"})
        assert view_func is not None

    def test_viewset_has_correct_attributes(self):
        """Test that viewset has correct attributes."""
        viewset = create_test_viewset()

        assert hasattr(viewset, "storage")
        assert hasattr(viewset, "queue")
        assert hasattr(viewset, "backend")
        assert hasattr(viewset, "agent_card")
        assert hasattr(viewset, "agent_executor")
        assert hasattr(viewset, "rpc")
        assert hasattr(viewset, "stream")
        assert hasattr(viewset, "agent_card_view")


@pytest.mark.asyncio
@pytest.mark.django_db
class TestA2AViewSetAsync:
    """Test async ViewSet functionality."""

    async def test_rpc_handler_exists(self):
        """Test that RPC handler method exists."""
        viewset = create_test_viewset()

        assert hasattr(viewset, "_handle_tasks_send")
        assert hasattr(viewset, "_handle_tasks_get")
        assert hasattr(viewset, "_handle_tasks_cancel")
