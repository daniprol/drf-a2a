"""Authentication backends for A2A-DRF."""

from abc import ABC, abstractmethod
from rest_framework.authentication import BaseAuthentication
from rest_framework.request import Request
from typing import Optional, Tuple, Any


class A2AAuthentication(BaseAuthentication, ABC):
    """Base class for A2A authentication."""

    @abstractmethod
    def authenticate(self, request: Request) -> Optional[Tuple[Any, Any]]:
        """Authenticate request and return (user, auth) tuple or None."""
        pass

    def authenticate_header(self, request: Request) -> str:
        """Return authentication header for 401 responses."""
        return 'Bearer realm="api"'


class MultiAuthentication(BaseAuthentication):
    """Try multiple authentication methods in order.

    First successful authentication wins.
    """

    def __init__(self, *authenticators):
        self.authenticators = authenticators

    def authenticate(self, request: Request) -> Optional[Tuple[Any, Any]]:
        """Try each authenticator in order."""
        for auth_class in self.authenticators:
            try:
                auth_instance = auth_class() if isinstance(auth_class, type) else auth_class
                result = auth_instance.authenticate(request)
                if result is not None:
                    return result
            except Exception:
                # Continue to next authenticator on failure
                continue

        return None

    def authenticate_header(self, request: Request) -> str:
        """Return header from first authenticator."""
        if self.authenticators:
            auth = self.authenticators[0]
            auth_instance = auth() if isinstance(auth, type) else auth
            return auth_instance.authenticate_header(request)
        return 'Bearer realm="api"'


# Backward-compatible aliases used by documentation and previous releases.
BaseA2AAuthentication = A2AAuthentication
MultiA2AAuthentication = MultiAuthentication
