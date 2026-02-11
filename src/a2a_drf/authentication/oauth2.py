"""OAuth2 authentication for A2A-DRF."""

from typing import Optional, Tuple, Any
from rest_framework.request import Request
from rest_framework.exceptions import AuthenticationFailed

try:
    from oauth2_provider.contrib.rest_framework import OAuth2Authentication
    from oauth2_provider.models import AccessToken

    OAUTH2_AVAILABLE = True
except ImportError:
    OAUTH2_AVAILABLE = False

from a2a_drf.authentication.base import A2AAuthentication


class OAuth2A2AAuthentication(A2AAuthentication):
    """OAuth2 authentication using django-oauth-toolkit.

    Requires: pip install django-oauth-toolkit
    """

    def __init__(self):
        if not OAUTH2_AVAILABLE:
            raise ImportError(
                "django-oauth-toolkit is required for OAuth2A2AAuthentication. "
                "Install with: pip install django-oauth-toolkit"
            )
        self.oauth2_auth = OAuth2Authentication()

    def authenticate(self, request: Request) -> Optional[Tuple[Any, Any]]:
        """Authenticate using OAuth2 Bearer token."""
        auth_header = request.headers.get("Authorization", "")

        if not auth_header.startswith("Bearer "):
            return None

        try:
            return self.oauth2_auth.authenticate(request)
        except AuthenticationFailed:
            raise
        except Exception as e:
            raise AuthenticationFailed(f"OAuth2 authentication failed: {str(e)}")

    def authenticate_header(self, request: Request) -> str:
        """Return WWW-Authenticate header."""
        return 'Bearer realm="api", error="invalid_token"'


class OAuth2ScopePermission:
    """Permission class to check OAuth2 scopes.

    Usage:
        permission_classes = [OAuth2ScopePermission]
        required_scopes = ['read:tasks', 'write:tasks']
    """

    def __init__(self, required_scopes=None):
        self.required_scopes = set(required_scopes or [])

    def has_permission(self, request, view):
        """Check if user has required scopes."""
        # Get scopes from OAuth2 token
        auth = getattr(request, "auth", None)
        if not auth:
            return False

        # For django-oauth-toolkit
        if hasattr(auth, "scopes"):
            token_scopes = set(auth.scopes.split())
            return self.required_scopes.issubset(token_scopes)

        return False

    def has_object_permission(self, request, view, obj):
        """Check object-level permissions."""
        return self.has_permission(request, view)
