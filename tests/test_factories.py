"""Tests for A2A-DRF factories."""

import pytest
from a2a_drf.factories import create_a2a_viewset, A2AViewSetFactory


class TestA2AViewSetFactory:
    """Test A2A ViewSet factory."""

    def test_create_basic_viewset(self):
        """Test creating a basic viewset."""
        agent_card = {"name": "Test Agent"}

        class TestExecutor:
            async def execute(self, message):
                return {"result": "success"}

        ViewSet = create_a2a_viewset(
            agent_card=agent_card,
            agent_executor=TestExecutor(),
        )

        assert ViewSet is not None
        assert hasattr(ViewSet, "rpc")
        assert hasattr(ViewSet, "stream")
        assert hasattr(ViewSet, "agent_card_view")

    def test_factory_chaining(self):
        """Test factory method chaining."""
        agent_card = {"name": "Test Agent"}

        class TestExecutor:
            async def execute(self, message):
                return {"result": "success"}

        factory = A2AViewSetFactory()
        ViewSet = factory.with_agent_card(agent_card).with_executor(TestExecutor()).build()

        assert ViewSet is not None
        assert ViewSet.agent_card == agent_card
