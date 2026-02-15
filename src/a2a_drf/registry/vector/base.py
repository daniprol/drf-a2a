"""Vector index abstractions for semantic registry search."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class VectorIndexBackend(ABC):
    """Abstract vector index backend."""

    @abstractmethod
    async def upsert(self, agent_id: str, embedding: list[float], metadata: dict[str, Any]) -> None:
        """Insert or update one embedding by `agent_id`."""

    @abstractmethod
    async def delete(self, agent_id: str) -> None:
        """Delete one vector entry."""

    @abstractmethod
    async def query(
        self,
        embedding: list[float],
        limit: int = 20,
        filters: dict[str, Any] | None = None,
    ) -> list[tuple[str, float]]:
        """Return `(agent_id, score)` tuples sorted by score desc."""

    @abstractmethod
    async def stats(self) -> dict[str, Any]:
        """Return backend-level stats."""
