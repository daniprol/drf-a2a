"""In-memory storage backend for registry data."""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime
from typing import Any

from a2a_drf.registry.storage.base import RegistryStorage


class InMemoryRegistryStorage(RegistryStorage):
    """Simple in-memory registry store for development and tests."""

    def __init__(self):
        self._agents: dict[str, dict[str, Any]] = {}
        self._snapshots: list[dict[str, Any]] = []
        self._access: dict[str, set[str]] = {}

    async def upsert_agent(self, agent: dict[str, Any]) -> dict[str, Any]:
        payload = deepcopy(agent)
        now = datetime.now(UTC).isoformat()
        existing = self._agents.get(str(payload["agent_id"]))
        if existing is None:
            payload.setdefault("created_at", now)
        else:
            payload.setdefault("created_at", existing.get("created_at", now))
        payload["updated_at"] = now
        self._agents[str(payload["agent_id"])] = payload
        return deepcopy(payload)

    async def get_agent(self, agent_id: str) -> dict[str, Any] | None:
        value = self._agents.get(agent_id)
        return deepcopy(value) if value is not None else None

    async def list_agents(self) -> list[dict[str, Any]]:
        return [deepcopy(record) for record in self._agents.values()]

    async def delete_agent(self, agent_id: str) -> bool:
        self._access.pop(agent_id, None)
        return self._agents.pop(agent_id, None) is not None

    async def save_snapshot(
        self,
        agent_id: str,
        agent_card_json: dict[str, Any],
        snapshot_source: str,
    ) -> None:
        self._snapshots.append(
            {
                "agent_id": agent_id,
                "agent_card_json": deepcopy(agent_card_json),
                "snapshot_source": snapshot_source,
                "created_at": datetime.now(UTC).isoformat(),
            }
        )

    async def replace_access(self, agent_id: str, principals: list[str]) -> None:
        self._access[agent_id] = {value.strip() for value in principals if value.strip()}

    async def get_access(self, agent_id: str) -> set[str]:
        return set(self._access.get(agent_id, set()))

    async def list_extensions(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for record in self._agents.values():
            card = record.get("agent_card_json") or {}
            for extension in card.get("extensions", []) or []:
                uri = extension.get("uri") if isinstance(extension, dict) else None
                if uri:
                    counts[str(uri)] = counts.get(str(uri), 0) + 1
        return counts
