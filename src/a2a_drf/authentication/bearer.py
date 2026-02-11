"""Bearer/JWT authentication for A2A-DRF."""

from typing import Optional, Tuple, Any
from rest_framework.request import Request
from rest_framework.exceptions import AuthenticationFailed

try:
    from rest_framework_simplejwt.authentication import JWTAuthentication

    JWT_AVAILABLE = True
except ImportError:
    JWT_AVAILABLE = False

from a2a_drf.authentication.base import A2AAuthentication


class BearerAuthentication(A2AAuthentication):
    """Bearer token authentication using JWT.

    Requires: pip install djangorestframework-simplejwt
    """

    keyword = "Bearer"

    def __init__(self):
        if not JWT_AVAILABLE:
            raise ImportError(
                "djangorestframework-simplejwt is required for BearerAuthentication. "
                "Install with: pip install djangorestframework-simplejwt"
            )
        self.jwt_auth = JWTAuthentication()

    def authenticate(self, request: Request) -> Optional[Tuple[Any, Any]]:
        """Authenticate using JWT Bearer token."""
        auth_header = request.headers.get("Authorization", "")

        if not auth_header.startswith(f"{self.keyword} "):
            return None

        try:
            return self.jwt_auth.authenticate(request)
        except AuthenticationFailed:
            raise
        except Exception as e:
            raise AuthenticationFailed(f"Invalid token: {str(e)}")

    def authenticate_header(self, request: Request) -> str:
        """Return WWW-Authenticate header."""
        return f'{self.keyword} realm="api"'


class BasicTokenAuthentication(A2AAuthentication):
    """Simple token authentication (non-JWT).

    For simple API token authentication without JWT complexity.
    """

    keyword = "Token"

    def authenticate(self, request: Request) -> Optional[Tuple[Any, Any]]:
        """Authenticate using simple token."""
        auth_header = request.headers.get("Authorization", "")

        if not auth_header.startswith(f"{self.keyword} "):
            return None

        token = auth_header[len(f"{self.keyword} ") :].strip()

        # Implement your token validation logic here
        # This is a placeholder - integrate with your token model
        user = self._validate_token(token)

        if user is None:
            raise AuthenticationFailed("Invalid token")

        return (user, token)

    def _validate_token(self, token: str) -> Optional[Any]:
        """Validate token and return user.

        Override this method to integrate with your token storage.
        """
        # Placeholder - implement based on your token model
        return None

    def authenticate_header(self, request: Request) -> str:
        """Return WWW-Authenticate header."""
        return f'{self.keyword} realm="api"'
