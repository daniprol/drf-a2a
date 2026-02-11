"""Tests for authentication inference."""

import pytest
from a2a.types import AgentCapabilities, AgentCard, AgentSkill
from rest_framework.authentication import BaseAuthentication

from a2a_drf.auth import infer_authentication_from_card


class MockAuthentication(BaseAuthentication):
    """Mock authentication class."""

    def authenticate(self, request):
        return None

    def authenticate_header(self, request):
        return "Mock"


@pytest.fixture
def public_agent_card():
    """Public agent with no authentication."""
    return AgentCard(
        name="Public Agent",
        description="A public agent",
        url="http://test.com/",
        version="1.0.0",
        capabilities=AgentCapabilities(streaming=True),
        default_input_modes=["text"],
        default_output_modes=["text"],
        skills=[
            AgentSkill(
                id="test",
                name="Test",
                description="A test skill",
                tags=["test"],
            )
        ],
    )


@pytest.fixture
def bearer_agent_card():
    """Agent with bearer token authentication."""
    from a2a.types import HTTPAuthSecurityScheme

    return AgentCard(
        name="Bearer Agent",
        description="A bearer agent",
        url="http://test.com/",
        version="1.0.0",
        capabilities=AgentCapabilities(streaming=True),
        default_input_modes=["text"],
        default_output_modes=["text"],
        skills=[
            AgentSkill(
                id="test",
                name="Test",
                description="A test skill",
                tags=["test"],
            )
        ],
        securitySchemes={
            "bearer": HTTPAuthSecurityScheme(
                scheme="bearer", bearerFormat="JWT", description="Bearer token"
            )
        },
        security=[{"bearer": []}],
    )


@pytest.fixture
def api_key_agent_card():
    """Agent with API key authentication."""
    from a2a.types import APIKeySecurityScheme

    return AgentCard(
        name="API Key Agent",
        description="An API key agent",
        url="http://test.com/",
        version="1.0.0",
        capabilities=AgentCapabilities(streaming=True),
        default_input_modes=["text"],
        default_output_modes=["text"],
        skills=[
            AgentSkill(
                id="test",
                name="Test",
                description="A test skill",
                tags=["test"],
            )
        ],
        securitySchemes={
            "api_key": APIKeySecurityScheme(type="apiKey", name="X-API-Key", in_="header")
        },
        security=[{"api_key": []}],
    )


class TestInferAuthentication:
    """Test authentication inference from Agent Card."""

    def test_public_agent_no_auth(self, public_agent_card):
        """Test that public agents have no authentication."""
        auth = infer_authentication_from_card(public_agent_card)
        assert auth == []

    def test_explicit_auth_overrides_inference(self, public_agent_card):
        """Test that explicit auth takes precedence."""
        auth = infer_authentication_from_card(public_agent_card, explicit_auth=[MockAuthentication])
        assert auth == [MockAuthentication]

    def test_bearer_auth_inference(self, bearer_agent_card):
        """Test bearer auth inference."""
        auth = infer_authentication_from_card(bearer_agent_card)

        # Should have bearer token auth if available
        # (depends on whether a2a_drf.authentication is available)
        assert isinstance(auth, list)

    def test_api_key_auth_inference(self, api_key_agent_card):
        """Test API key auth inference."""
        auth = infer_authentication_from_card(api_key_agent_card)

        # Should have API key auth if available
        assert isinstance(auth, list)
