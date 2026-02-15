"""Vector backends for registry semantic search."""

from a2a_drf.registry.vector.base import VectorIndexBackend
from a2a_drf.registry.vector.faiss import FaissVectorIndex
from a2a_drf.registry.vector.in_memory import InMemoryVectorIndex
from a2a_drf.registry.vector.pgvector import PgVectorIndex

__all__ = ["FaissVectorIndex", "InMemoryVectorIndex", "PgVectorIndex", "VectorIndexBackend"]
