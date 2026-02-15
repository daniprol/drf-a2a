"""Schema utilities for A2A-DRF."""

from a2a_drf.schema.extensions import A2AViewSetExtension, preprocess_a2a_schema
from a2a_drf.schema.registry_extensions import RegistryViewSetExtension

__all__ = ["A2AViewSetExtension", "RegistryViewSetExtension", "preprocess_a2a_schema"]
