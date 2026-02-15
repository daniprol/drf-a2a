"""Tests for registry discovery and optional gateway endpoints."""

from __future__ import annotations

import pytest
from a2a.types import AgentCard
from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APIClient

from a2a_drf.factories import create_a2a_viewset
from a2a_drf.registry.autoregister import sync_local_agents
from a2a_drf.registry.viewsets import RegistryViewSet


@pytest.fixture(autouse=True)
def reset_registry_viewset_singletons():
    """Ensure singleton services are reset between tests."""
    RegistryViewSet._registry_service = None
    RegistryViewSet._gateway_service = None


@pytest.fixture
def api_client(db):
    user_model = get_user_model()
    user = user_model.objects.create_user(username="alice", password="secret")
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def card_payload():
    return {
        "name": "Travel Agent",
        "description": "Helps with travel plans",
        "url": "https://example.com/agents/travel/",
        "version": "1.0.0",
        "capabilities": {"streaming": True},
        "defaultInputModes": ["text"],
        "defaultOutputModes": ["text"],
        "skills": [
            {
                "id": "travel.plan",
                "name": "Plan trips",
                "description": "Creates a trip plan",
                "tags": ["travel", "plan"],
            }
        ],
    }


@pytest.mark.django_db
@override_settings(
    A2A_DRF={
        "STORAGE_BACKEND": "memory",
        "QUEUE_BACKEND": "memory",
        "TASK_BACKEND": "asyncio",
        "REGISTRY_ENABLED": True,
        "REGISTRY_STORAGE_BACKEND": "registry_memory",
    }
)
def test_registry_register_and_search(api_client, card_payload):
    create_response = api_client.post(
        "/registry/agents/",
        {
            "card": card_payload,
            "source_type": "external",
            "visibility": "private",
            "tags": ["travel"],
        },
        format="json",
    )
    assert create_response.status_code == status.HTTP_201_CREATED
    agent_id = create_response.data["agent_id"]

    list_response = api_client.get("/registry/agents/?q=travel")
    assert list_response.status_code == status.HTTP_200_OK
    assert list_response.data["count"] == 1
    assert list_response.data["results"][0]["agent_id"] == agent_id

    detail_response = api_client.get(f"/registry/agents/{agent_id}/")
    assert detail_response.status_code == status.HTTP_200_OK
    assert detail_response.data["name"] == "Travel Agent"


@pytest.mark.django_db
@override_settings(
    A2A_DRF={
        "STORAGE_BACKEND": "memory",
        "QUEUE_BACKEND": "memory",
        "TASK_BACKEND": "asyncio",
        "REGISTRY_ENABLED": True,
        "REGISTRY_STORAGE_BACKEND": "registry_memory",
    }
)
def test_registry_jsonrpc_register_and_list(api_client, card_payload):
    payload = {
        "jsonrpc": "2.0",
        "method": "registry.registerAgent",
        "params": {
            "card": card_payload,
            "visibility": "private",
        },
        "id": "req-1",
    }
    response = api_client.post("/registry/jsonrpc/", payload, format="json")
    assert response.status_code == status.HTTP_200_OK
    assert response.data["result"]["name"] == "Travel Agent"

    list_payload = {
        "jsonrpc": "2.0",
        "method": "registry.listAgents",
        "params": {"q": "travel"},
        "id": "req-2",
    }
    list_response = api_client.post("/registry/jsonrpc/", list_payload, format="json")
    assert list_response.status_code == status.HTTP_200_OK
    assert list_response.data["result"]["count"] == 1


@pytest.mark.django_db
@override_settings(
    A2A_DRF={
        "STORAGE_BACKEND": "memory",
        "QUEUE_BACKEND": "memory",
        "TASK_BACKEND": "asyncio",
        "REGISTRY_ENABLED": True,
        "REGISTRY_STORAGE_BACKEND": "registry_memory",
        "REGISTRY_GATEWAY_ENABLED": False,
    }
)
def test_registry_gateway_disabled_returns_501(api_client, card_payload):
    create_response = api_client.post(
        "/registry/agents/",
        {
            "card": card_payload,
            "source_type": "external",
            "visibility": "private",
            "rpc_url": "https://example.com/agents/travel/rpc/",
        },
        format="json",
    )
    assert create_response.status_code == status.HTTP_201_CREATED
    agent_id = create_response.data["agent_id"]

    proxy_response = api_client.post(
        f"/registry/agents/{agent_id}/rpc/",
        {"jsonrpc": "2.0", "method": "tasks/get", "params": {"id": "task-1"}, "id": "req-1"},
        format="json",
    )
    assert proxy_response.status_code == status.HTTP_501_NOT_IMPLEMENTED


@pytest.mark.django_db
@override_settings(
    A2A_DRF={
        "STORAGE_BACKEND": "memory",
        "QUEUE_BACKEND": "memory",
        "TASK_BACKEND": "asyncio",
        "REGISTRY_ENABLED": True,
        "REGISTRY_STORAGE_BACKEND": "registry_memory",
    }
)
def test_sync_local_agents_registers_router_mapping(card_payload):
    class EchoExecutor:
        async def execute(self, message):
            return message

        async def cancel(self):
            return None

    card = AgentCard.model_validate(card_payload)
    viewset = create_a2a_viewset(agent_card=card, agent_executor=EchoExecutor())

    report = sync_local_agents(
        {"agents/travel": viewset},
        base_url="https://registry.local",
        visibility="private",
        dry_run=False,
    )

    assert report.created_or_updated == 1
    assert report.skipped == 0
    assert report.errors == []
