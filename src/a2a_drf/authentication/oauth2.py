"""OAuth2 authentication for A2A-DRF."""

from typing import Any, Optional, Tuple

from rest_framework.exceptions import AuthenticationFailed
from rest_framework.request import Request

from a2a_drf.authentication.base import A2AAuthentication

try:
    from oauth2_provider.contrib.rest_framework import OAuth2Authentication as DOTOAuth2Authentication
except ImportError:
    OAUTH2_AVAILABLE = False
    DOTOAuth2Authentication = None  # type: ignore[assignment]
else:
    OAUTH2_AVAILABLE = True


class OAuth2A2AAuthentication(A2AAuthentication):
    """OAuth2 authentication using django-oauth-toolkit."""

    def __init__(self):
        if not OAUTH2_AVAILABLE:
            raise ImportError(
                "django-oauth-toolkit is required for OAuth2A2AAuthentication. "
                "Install with: pip install django-oauth-toolkit"
            )
        self.oauth2_auth = DOTOAuth2Authentication()

    def authenticate(self, request: Request) -> Optional[Tuple[Any, Any]]:
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return None

        try:
            return self.oauth2_auth.authenticate(request)
        except AuthenticationFailed:
            raise
        except Exception as e:
            raise AuthenticationFailed(f"OAuth2 authentication failed: {e}") from e

    def authenticate_header(self, request: Request) -> str:
        return 'Bearer realm="api", error="invalid_token"'


class OAuth2ScopePermission:
    """Permission class to check OAuth2 scopes."""

    def __init__(self, required_scopes=None):
        self.required_scopes = set(required_scopes or [])

    def has_permission(self, request, view):
        auth = getattr(request, "auth", None)
        if not auth:
            return False

        if hasattr(auth, "scopes"):
            token_scopes = set(auth.scopes.split())
            return self.required_scopes.issubset(token_scopes)

        return False

    def has_object_permission(self, request, view, obj):
        return self.has_permission(request, view)


OAuth2Authentication = OAuth2A2AAuthentication

