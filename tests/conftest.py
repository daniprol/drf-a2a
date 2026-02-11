"""Pytest configuration for A2A-DRF tests."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import django


def pytest_configure():
    """Configure Django settings for tests."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.settings")
    django.setup()


import pytest
from a2a.types import AgentCard, AgentCapabilities, AgentSkill


@pytest.fixture
def agent_card():
    """Sample agent card for tests."""
    return AgentCard(
        name="Test Agent",
        description="A test agent",
        url="http://test.com/",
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
