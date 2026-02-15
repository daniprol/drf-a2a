"""Storage abstractions for registry records."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class RegistryStorage(ABC):
    """Abstract storage backend for registry data."""

    @abstractmethod
    async def upsert_agent(self, agent: dict[str, Any]) -> dict[str, Any]:
        """Create or update an agent record."""

    @abstractmethod
    async def get_agent(self, agent_id: str) -> dict[str, Any] | None:
        """Get one agent by id."""

    @abstractmethod
    async def list_agents(self) -> list[dict[str, Any]]:
        """List all agent records."""

    @abstractmethod
    async def delete_agent(self, agent_id: str) -> bool:
        """Delete an agent by id."""

    @abstractmethod
    async def save_snapshot(
        self,
        agent_id: str,
        agent_card_json: dict[str, Any],
        snapshot_source: str,
    ) -> None:
        """Save a card snapshot for audit/history."""

    @abstractmethod
    async def replace_access(self, agent_id: str, principals: list[str]) -> None:
        """Replace allowed principals for an agent."""

    @abstractmethod
    async def get_access(self, agent_id: str) -> set[str]:
        """Get principal identifiers with explicit access."""

    @abstractmethod
    async def list_extensions(self) -> dict[str, int]:
        """Return extension URI usage counts."""
