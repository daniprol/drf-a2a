"""Tests for A2A-DRF factories."""

import pytest
from a2a.types import AgentCard, AgentCapabilities, AgentSkill
from a2a_drf.factories import create_a2a_viewset
from a2a_drf.storage.in_memory import InMemoryTaskStorage
from a2a_drf.queue.in_memory import InMemoryQueue
from a2a_drf.backend.asyncio import AsyncioTaskBackend


class MockExecutor:
    """Mock executor for testing."""

    async def execute(self, message):
        from a2a.types import Message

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


class TestCreateA2AViewSet:
    """Test create_a2a_viewset factory function."""

    def test_create_basic_viewset(self):
        """Test creating a basic viewset with defaults."""
        agent_card = get_test_agent_card()

        ViewSet = create_a2a_viewset(
            agent_card=agent_card,
            agent_executor=MockExecutor(),
        )

        assert ViewSet is not None
        assert hasattr(ViewSet, "rpc")
        assert hasattr(ViewSet, "stream")
        assert hasattr(ViewSet, "agent_card_view")
        assert ViewSet.agent_card == agent_card
        assert ViewSet.agent_executor is not None

    def test_viewset_with_custom_storage(self):
        """Test creating viewset with custom storage."""
        agent_card = get_test_agent_card()
        storage = InMemoryTaskStorage()

        ViewSet = create_a2a_viewset(
            agent_card=agent_card,
            agent_executor=MockExecutor(),
            storage=storage,
        )

        assert ViewSet.storage == storage

    def test_viewset_with_custom_queue(self):
        """Test creating viewset with custom queue."""
        agent_card = get_test_agent_card()
        queue = InMemoryQueue()

        ViewSet = create_a2a_viewset(
            agent_card=agent_card,
            agent_executor=MockExecutor(),
            queue=queue,
        )

        assert ViewSet.queue == queue

    def test_viewset_with_string_backends(self):
        """Test creating viewset with string backend references."""
        agent_card = get_test_agent_card()

        ViewSet = create_a2a_viewset(
            agent_card=agent_card,
            agent_executor=MockExecutor(),
            storage="a2a_drf.storage.in_memory:InMemoryTaskStorage",
            queue="a2a_drf.queue.in_memory:InMemoryQueue",
        )

        assert ViewSet is not None
        assert hasattr(ViewSet, "storage")
        assert hasattr(ViewSet, "queue")

    def test_viewset_class_name(self):
        """Test that viewset gets correct class name."""
        agent_card = get_test_agent_card()
        agent_card.name = "Travel Planner"

        ViewSet = create_a2a_viewset(
            agent_card=agent_card,
            agent_executor=MockExecutor(),
        )

        assert ViewSet.__name__ == "TravelPlannerViewSet"

    def test_viewset_with_explicit_backend(self):
        """Test creating viewset with explicit backend class."""
        agent_card = get_test_agent_card()
        storage = InMemoryTaskStorage()
        backend = AsyncioTaskBackend(storage=storage)

        ViewSet = create_a2a_viewset(
            agent_card=agent_card,
            agent_executor=MockExecutor(),
            backend=backend,
        )

        assert ViewSet.backend == backend


class TestSettingsIntegration:
    """Test integration with Django settings."""

    def test_get_default_settings(self):
        """Test getting default settings."""
        from a2a_drf.settings import get_a2a_settings, A2ADrfSettings

        settings = get_a2a_settings()

        assert isinstance(settings, A2ADrfSettings)
        assert "memory" in settings.STORAGE_BACKEND
        assert "memory" in settings.QUEUE_BACKEND

    def test_instantiate_memory_storage(self):
        """Test instantiating memory storage from settings."""
        from a2a_drf.settings import get_a2a_settings

        settings = get_a2a_settings()
        storage = settings.get_storage_backend()

        assert storage is not None
        assert isinstance(storage, InMemoryTaskStorage)

    def test_instantiate_memory_queue(self):
        """Test instantiating memory queue from settings."""
        from a2a_drf.settings import get_a2a_settings

        settings = get_a2a_settings()
        queue = settings.get_queue_backend()

        assert queue is not None

    def test_shortcut_backend_loading(self):
        """Test shortcut backend loading."""
        from a2a_drf.settings import load_backend_class

        cls = load_backend_class("a2a_drf.storage.in_memory:InMemoryTaskStorage")
        assert cls == InMemoryTaskStorage

    def test_invalid_backend_spec(self):
        """Test that invalid backend spec raises error."""
        from a2a_drf.settings import load_backend_class

        with pytest.raises(ValueError):
            load_backend_class("invalid")
