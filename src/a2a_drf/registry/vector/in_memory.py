"""In-memory vector index backend."""

from __future__ import annotations

import math
from typing import Any

from a2a_drf.registry.vector.base import VectorIndexBackend


class InMemoryVectorIndex(VectorIndexBackend):
    """Simple cosine similarity vector index for local/dev usage."""

    def __init__(self):
        self._vectors: dict[str, list[float]] = {}
        self._meta: dict[str, dict[str, Any]] = {}

    async def upsert(self, agent_id: str, embedding: list[float], metadata: dict[str, Any]) -> None:
        self._vectors[agent_id] = embedding
        self._meta[agent_id] = metadata

    async def delete(self, agent_id: str) -> None:
        self._vectors.pop(agent_id, None)
        self._meta.pop(agent_id, None)

    async def query(
        self,
        embedding: list[float],
        limit: int = 20,
        filters: dict[str, Any] | None = None,
    ) -> list[tuple[str, float]]:
        filters = filters or {}
        hits: list[tuple[str, float]] = []

        for agent_id, candidate in self._vectors.items():
            metadata = self._meta.get(agent_id, {})
            if not self._matches_filters(metadata, filters):
                continue
            score = _cosine_similarity(embedding, candidate)
            hits.append((agent_id, score))

        hits.sort(key=lambda item: item[1], reverse=True)
        return hits[:limit]

    async def stats(self) -> dict[str, Any]:
        dimension = 0
        if self._vectors:
            dimension = len(next(iter(self._vectors.values())))
        return {
            "backend": "inmemory",
            "count": len(self._vectors),
            "dimension": dimension,
        }

    @staticmethod
    def _matches_filters(metadata: dict[str, Any], filters: dict[str, Any]) -> bool:
        for key, expected in filters.items():
            value = metadata.get(key)
            if isinstance(expected, (list, set, tuple)):
                if value not in expected:
                    return False
            elif value != expected:
                return False
        return True


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right:
        return 0.0
    if len(left) != len(right):
        return 0.0

    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if left_norm == 0.0 or right_norm == 0.0:
        return 0.0
    return dot / (left_norm * right_norm)
