"""Bearer/JWT authentication for A2A-DRF."""

from typing import Any, Optional, Tuple

from rest_framework.exceptions import AuthenticationFailed
from rest_framework.request import Request

from a2a_drf.authentication.base import A2AAuthentication

try:
    from rest_framework_simplejwt.authentication import JWTAuthentication as SimpleJWTAuthentication
except ImportError:
    JWT_AVAILABLE = False
    SimpleJWTAuthentication = None  # type: ignore[assignment]
else:
    JWT_AVAILABLE = True


class BearerAuthentication(A2AAuthentication):
    """Bearer token authentication using SimpleJWT."""

    keyword = "Bearer"

    def __init__(self):
        if not JWT_AVAILABLE:
            raise ImportError(
                "djangorestframework-simplejwt is required for BearerAuthentication. "
                "Install with: pip install djangorestframework-simplejwt"
            )
        self.jwt_auth = SimpleJWTAuthentication()

    def authenticate(self, request: Request) -> Optional[Tuple[Any, Any]]:
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith(f"{self.keyword} "):
            return None

        try:
            return self.jwt_auth.authenticate(request)
        except AuthenticationFailed:
            raise
        except Exception as e:
            raise AuthenticationFailed(f"Invalid token: {e}") from e

    def authenticate_header(self, request: Request) -> str:
        return f'{self.keyword} realm="api"'


class BasicTokenAuthentication(A2AAuthentication):
    """Simple token authentication (non-JWT)."""

    keyword = "Token"

    def authenticate(self, request: Request) -> Optional[Tuple[Any, Any]]:
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith(f"{self.keyword} "):
            return None

        token = auth_header[len(f"{self.keyword} ") :].strip()
        user = self._validate_token(token)
        if user is None:
            raise AuthenticationFailed("Invalid token")
        return (user, token)

    def _validate_token(self, token: str) -> Optional[Any]:
        """Validate token and return user.

        Override this to integrate with custom token storage.
        """
        return None

    def authenticate_header(self, request: Request) -> str:
        return f'{self.keyword} realm="api"'


class JWTAuthentication(BearerAuthentication):
    """Backward-compatible alias for BearerAuthentication."""


BearerTokenAuthentication = BearerAuthentication

