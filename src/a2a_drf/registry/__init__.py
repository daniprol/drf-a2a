"""A2A registry subsystem for discovery and optional gateway proxying."""

from a2a_drf.registry.autoregister import autoregister_local_agents, sync_local_agents
from a2a_drf.registry.factories import create_registry_service
from a2a_drf.registry.urls import registry_patterns
from a2a_drf.registry.viewsets import RegistryViewSet

__all__ = [
    "RegistryViewSet",
    "autoregister_local_agents",
    "create_registry_service",
    "registry_patterns",
    "sync_local_agents",
]
