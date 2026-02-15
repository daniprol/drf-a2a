"""Embedding providers for semantic search."""

from a2a_drf.registry.embeddings.azure_openai import AzureOpenAIEmbeddingBackend
from a2a_drf.registry.embeddings.base import EmbeddingBackend

__all__ = ["AzureOpenAIEmbeddingBackend", "EmbeddingBackend"]
