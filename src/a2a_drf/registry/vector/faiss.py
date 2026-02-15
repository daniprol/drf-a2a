"""FAISS-backed vector index backend."""

from __future__ import annotations

from typing import Any

from a2a_drf.registry.vector.base import VectorIndexBackend


class FaissVectorIndex(VectorIndexBackend):
    """FAISS index backend (requires `faiss-cpu` and `numpy`)."""

    def __init__(self):
        try:
            import faiss
            import numpy as np
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise ImportError(
                "FAISS backend requires `faiss-cpu` and `numpy`. Install optional deps first."
            ) from exc

        self.faiss = faiss
        self.np = np
        self._ids: list[str] = []
        self._vectors: dict[str, list[float]] = {}
        self._meta: dict[str, dict[str, Any]] = {}
        self._index = None

    async def upsert(self, agent_id: str, embedding: list[float], metadata: dict[str, Any]) -> None:
        self._vectors[agent_id] = embedding
        self._meta[agent_id] = metadata
        self._rebuild_index()

    async def delete(self, agent_id: str) -> None:
        self._vectors.pop(agent_id, None)
        self._meta.pop(agent_id, None)
        self._rebuild_index()

    async def query(
        self,
        embedding: list[float],
        limit: int = 20,
        filters: dict[str, Any] | None = None,
    ) -> list[tuple[str, float]]:
        if self._index is None or not self._ids:
            return []

        filters = filters or {}
        vector = self.np.array([embedding], dtype="float32")
        self.faiss.normalize_L2(vector)
        distances, indices = self._index.search(vector, min(limit * 3, len(self._ids)))

        hits: list[tuple[str, float]] = []
        for idx, score in zip(indices[0], distances[0], strict=True):
            if idx < 0 or idx >= len(self._ids):
                continue
            agent_id = self._ids[idx]
            metadata = self._meta.get(agent_id, {})
            if not self._matches_filters(metadata, filters):
                continue
            hits.append((agent_id, float(score)))
            if len(hits) >= limit:
                break
        return hits

    async def stats(self) -> dict[str, Any]:
        dimension = 0
        if self._vectors:
            dimension = len(next(iter(self._vectors.values())))
        return {
            "backend": "faiss",
            "count": len(self._vectors),
            "dimension": dimension,
        }

    def _rebuild_index(self) -> None:
        self._ids = sorted(self._vectors.keys())
        if not self._ids:
            self._index = None
            return

        first = self._vectors[self._ids[0]]
        matrix = self.np.array([self._vectors[agent_id] for agent_id in self._ids], dtype="float32")
        self.faiss.normalize_L2(matrix)
        index = self.faiss.IndexFlatIP(len(first))
        index.add(matrix)
        self._index = index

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
