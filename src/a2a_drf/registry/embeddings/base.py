"""Embedding backend abstractions."""

from __future__ import annotations

from abc import ABC, abstractmethod


class EmbeddingBackend(ABC):
    """Abstract embedding provider interface."""

    @abstractmethod
    async def embed_text(self, text: str) -> list[float]:
        """Generate one embedding vector for `text`."""
