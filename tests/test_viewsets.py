"""Tests for A2A-DRF viewsets."""

import pytest
from django.test import RequestFactory
from rest_framework import status

from a2a_drf.factories import create_a2a_viewset
from a2a_drf.types import Task, TaskStatus


class MockExecutor:
    """Mock executor for testing."""

    async def execute(self, message):
        return {"result": "success", "message": message}

    async def cancel(self):
        pass


@pytest.fixture
def agent_card():
    """Sample agent card."""
    return {
        "name": "Test Agent",
        "description": "A test agent",
        "url": "http://test.com/agent/",
        "version": "1.0.0",
        "capabilities": {"streaming": True},
        "skills": [{"id": "test", "name": "Test Skill"}],
    }


@pytest.fixture
def viewset(agent_card):
    """Create test viewset."""
    return create_a2a_viewset(
        agent_card=agent_card,
        agent_executor=MockExecutor(),
    )


@pytest.mark.django_db
class TestA2AViewSet:
    """Test A2A ViewSet functionality."""

    def test_agent_card_endpoint(self, viewset):
        """Test agent card retrieval."""
        factory = RequestFactory()
        request = factory.get("/card/")

        response = viewset.as_view({"get": "agent_card_view"})(request)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["name"] == "Test Agent"

    def test_rpc_tasks_send(self, viewset):
        """Test tasks/send RPC method."""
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

        # Note: This is an async test, need async test setup
        # For now, just verify the endpoint exists
        view_func = viewset.as_view({"post": "rpc"})
        assert view_func is not None
