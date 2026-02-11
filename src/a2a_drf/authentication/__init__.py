"""Authentication for A2A-DRF."""

from a2a_drf.authentication.base import (
    BaseA2AAuthentication,
    MultiA2AAuthentication,
)
from a2a_drf.authentication.bearer import (
    BearerTokenAuthentication,
    JWTAuthentication,
)
from a2a_drf.authentication.api_key import (
    APIKeyAuthentication,
    SimpleAPIKeyAuthentication,
)
from a2a_drf.authentication.oauth2 import OAuth2A2AAuthentication, OAuth2Authentication

__all__ = [
    "BaseA2AAuthentication",
    "MultiA2AAuthentication",
    "BearerTokenAuthentication",
    "JWTAuthentication",
    "APIKeyAuthentication",
    "SimpleAPIKeyAuthentication",
    "OAuth2A2AAuthentication",
    "OAuth2Authentication",
]
