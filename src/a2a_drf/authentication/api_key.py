"""API Key authentication for A2A-DRF."""

from typing import Optional, Tuple, Any
from rest_framework.request import Request
from rest_framework.exceptions import AuthenticationFailed

try:
    from rest_framework_api_key.models import APIKey
    from rest_framework_api_key.permissions import BaseHasAPIKey

    API_KEY_AVAILABLE = True
except ImportError:
    API_KEY_AVAILABLE = False

from a2a_drf.authentication.base import A2AAuthentication


class APIKeyAuthentication(A2AAuthentication):
    """API Key authentication.

    Supports header-based API key: X-Api-Key: <key>

    Requires: pip install drf-api-key
    """

    keyword = "Api-Key"
    header = "X-Api-Key"

    def __init__(self):
        if not API_KEY_AVAILABLE:
            raise ImportError(
                "drf-api-key is required for APIKeyAuthentication. "
                "Install with: pip install drf-api-key"
            )

    def authenticate(self, request: Request) -> Optional[Tuple[Any, Any]]:
        """Authenticate using API key."""
        # Try header first
        key = request.headers.get(self.header)

        # Fallback to query param
        if not key:
            key = request.query_params.get("api_key")

        if not key:
            return None

        try:
            api_key = APIKey.objects.get_from_key(key)

            if not api_key.is_valid:
                raise AuthenticationFailed("API key is invalid or expired")

            # Return a simple API key user object
            user = APIKeyUser(api_key)
            return (user, api_key)

        except APIKey.DoesNotExist:
            raise AuthenticationFailed("Invalid API key")

    def authenticate_header(self, request: Request) -> str:
        """Return WWW-Authenticate header."""
        return f'{self.keyword} realm="api"'


class APIKeyUser:
    """Simple user object for API key authentication."""

    def __init__(self, api_key):
        self.api_key = api_key
        self.is_authenticated = True
        self.id = f"apikey_{api_key.id}"
        self.username = f"apikey_{api_key.id}"

    def __str__(self):
        return self.username


class SimpleAPIKeyAuthentication(A2AAuthentication):
    """Simple API Key authentication without drf-api-key dependency.

    Validates keys against a configured list or function.
    """

    header = "X-Api-Key"

    def __init__(self, key_validator=None, valid_keys=None):
        """Initialize with key validation.

        Args:
            key_validator: Function that takes key and returns user/None
            valid_keys: Set/list of valid keys (for simple validation)
        """
        self.key_validator = key_validator
        self.valid_keys = set(valid_keys) if valid_keys else set()

    def authenticate(self, request: Request) -> Optional[Tuple[Any, Any]]:
        """Authenticate using API key."""
        key = request.headers.get(self.header)

        if not key:
            key = request.query_params.get("api_key")

        if not key:
            return None

        # Use custom validator if provided
        if self.key_validator:
            user = self.key_validator(key)
            if user:
                return (user, key)
            raise AuthenticationFailed("Invalid API key")

        # Simple key validation
        if key in self.valid_keys:
            user = SimpleAPIKeyUser(key)
            return (user, key)

        raise AuthenticationFailed("Invalid API key")


class SimpleAPIKeyUser:
    """Simple user for SimpleAPIKeyAuthentication."""

    def __init__(self, key):
        self.key = key
        self.is_authenticated = True
        self.id = f"key_{hash(key) % 10000}"
        self.username = f"apikey_{self.id}"

    def __str__(self):
        return self.username
