"""Factories for registry storage/search/gateway components."""

from __future__ import annotations

from typing import Any

from a2a_drf.registry.embeddings.base import EmbeddingBackend
from a2a_drf.registry.gateway.service import RegistryGatewayService
from a2a_drf.registry.services import RegistryService
from a2a_drf.registry.storage.base import RegistryStorage
from a2a_drf.registry.vector.base import VectorIndexBackend
from a2a_drf.settings import get_a2a_settings, load_backend_class


def create_registry_storage(storage: str | type[Any] | None = None, **kwargs: Any) -> RegistryStorage:
    """Create registry storage backend instance."""
    settings = get_a2a_settings()

    if storage is None:
        return settings.get_registry_storage_backend()

    if isinstance(storage, str):
        cls = load_backend_class(storage, kind="registry_storage")
        return cls(**kwargs)

    if isinstance(storage, type):
        return storage(**kwargs)

    return storage


def create_vector_backend(
    vector_backend: str | type[Any] | None = None,
    **kwargs: Any,
) -> VectorIndexBackend | None:
    """Create optional vector backend instance."""
    settings = get_a2a_settings()

    if vector_backend is None:
        return settings.get_registry_vector_backend()

    if isinstance(vector_backend, str):
        cls = load_backend_class(vector_backend, kind="registry_vector")
        return cls(**kwargs)

    if isinstance(vector_backend, type):
        return vector_backend(**kwargs)

    return vector_backend


def create_embedding_backend(
    embedding_backend: str | type[Any] | None = None,
    **kwargs: Any,
) -> EmbeddingBackend | None:
    """Create optional embedding backend instance."""
    settings = get_a2a_settings()

    if embedding_backend is None:
        return settings.get_registry_embedding_backend()

    if isinstance(embedding_backend, str):
        cls = load_backend_class(embedding_backend, kind="registry_embedding")
        return cls(**kwargs)

    if isinstance(embedding_backend, type):
        return embedding_backend(**kwargs)

    return embedding_backend


def create_registry_service(
    storage: RegistryStorage | str | type[Any] | None = None,
    vector_backend: VectorIndexBackend | str | type[Any] | None = None,
    embedding_backend: EmbeddingBackend | str | type[Any] | None = None,
) -> RegistryService:
    """Create a configured `RegistryService` from settings and optional overrides."""
    settings = get_a2a_settings()

    storage_instance = (
        storage
        if isinstance(storage, RegistryStorage)
        else create_registry_storage(storage if isinstance(storage, (str, type)) else None)
    )

    vector_instance = (
        vector_backend
        if isinstance(vector_backend, VectorIndexBackend)
        else create_vector_backend(
            vector_backend if isinstance(vector_backend, (str, type)) else None,
        )
    )

    embedding_instance = (
        embedding_backend
        if isinstance(embedding_backend, EmbeddingBackend)
        else create_embedding_backend(
            embedding_backend if isinstance(embedding_backend, (str, type)) else None,
        )
    )

    return RegistryService(
        storage=storage_instance,
        vector_index=vector_instance,
        embedding_backend=embedding_instance,
        max_card_bytes=settings.REGISTRY_MAX_CARD_BYTES,
        allowed_schemes=settings.REGISTRY_ALLOWED_SCHEMES,
        allow_insecure_localhost=settings.REGISTRY_ALLOW_INSECURE_LOCALHOST,
        default_visibility=settings.REGISTRY_DEFAULT_VISIBILITY,
        lexical_weight=settings.REGISTRY_SEARCH_LEXICAL_WEIGHT,
        vector_weight=settings.REGISTRY_SEARCH_VECTOR_WEIGHT,
    )


def create_registry_gateway_service() -> RegistryGatewayService:
    """Create default registry gateway service."""
    settings = get_a2a_settings()
    return RegistryGatewayService(timeout_seconds=settings.REGISTRY_GATEWAY_TIMEOUT_SECONDS)
