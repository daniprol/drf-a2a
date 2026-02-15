"""Registry-specific exceptions."""


class RegistryError(Exception):
    """Base exception for registry operations."""


class RegistryValidationError(RegistryError):
    """Raised when registration payload is invalid."""


class RegistryPermissionError(RegistryError):
    """Raised when actor is not allowed to perform an operation."""


class RegistryNotFoundError(RegistryError):
    """Raised when an agent record does not exist."""


class RegistryMethodNotFoundError(RegistryError):
    """Raised when a registry JSON-RPC method is not implemented."""


class RegistryGatewayError(RegistryError):
    """Raised when gateway proxying fails."""
