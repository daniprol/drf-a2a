"""Custom exceptions for A2A-DRF.

This module provides A2A-specific exceptions that align with the a2a-sdk
exception hierarchy and JSON-RPC error codes.
"""


# Re-export a2a-sdk exceptions
from a2a.types import (
    A2AError,
    InternalError,
    InvalidParamsError,
    InvalidRequestError,
    MethodNotFoundError,
    PushNotificationNotSupportedError,
    TaskNotCancelableError,
    TaskNotFoundError,
    UnsupportedOperationError,
)
from rest_framework.exceptions import APIException


class A2ADRFError(APIException):
    """Base DRF exception for A2A errors.

    Maps to JSON-RPC error responses and provides appropriate HTTP status codes.
    """

    # JSON-RPC error codes
    PARSE_ERROR = -32700
    INVALID_REQUEST = -32600
    METHOD_NOT_FOUND = -32601
    INVALID_PARAMS = -32602
    INTERNAL_ERROR = -32603
    SERVER_ERROR = -32000
    TASK_NOT_FOUND = -32001
    TASK_NOT_CANCELABLE = -32002
    PUSH_NOTIFICATION_NOT_SUPPORTED = -32003
    UNSUPPORTED_OPERATION = -32004

    status_code = 500
    json_rpc_code = INTERNAL_ERROR
    default_detail = "Internal error"
    default_code = "internal_error"

    def __init__(
        self,
        detail: str | None = None,
        code: str | None = None,
        json_rpc_code: int | None = None,
    ):
        self.json_rpc_code = json_rpc_code or self.json_rpc_code
        super().__init__(detail, code)


def get_http_status(json_rpc_code: int) -> int:
    """Map JSON-RPC error code to HTTP status code.

    Args:
        json_rpc_code: The JSON-RPC error code.

    Returns:
        The appropriate HTTP status code.
    """
    status_map = {
        A2ADRFError.PARSE_ERROR: 400,
        A2ADRFError.INVALID_REQUEST: 400,
        A2ADRFError.METHOD_NOT_FOUND: 404,
        A2ADRFError.INVALID_PARAMS: 400,
        A2ADRFError.INTERNAL_ERROR: 500,
        A2ADRFError.SERVER_ERROR: 500,
        A2ADRFError.TASK_NOT_FOUND: 404,
        A2ADRFError.TASK_NOT_CANCELABLE: 409,
        A2ADRFError.PUSH_NOTIFICATION_NOT_SUPPORTED: 501,
        A2ADRFError.UNSUPPORTED_OPERATION: 501,
    }
    return status_map.get(json_rpc_code, 500)


def a2a_exception_to_drf(error: A2AError) -> A2ADRFError:
    """Convert an a2a-sdk exception to an A2ADRFError.

    Args:
        error: The a2a-sdk exception.

    Returns:
        The corresponding A2ADRFError.
    """
    exception_map = {
        InvalidRequestError: (A2ADRFError.INVALID_REQUEST, 400),
        MethodNotFoundError: (A2ADRFError.METHOD_NOT_FOUND, 404),
        InvalidParamsError: (A2ADRFError.INVALID_PARAMS, 400),
        InternalError: (A2ADRFError.INTERNAL_ERROR, 500),
        TaskNotFoundError: (A2ADRFError.TASK_NOT_FOUND, 404),
        TaskNotCancelableError: (A2ADRFError.TASK_NOT_CANCELABLE, 409),
        PushNotificationNotSupportedError: (
            A2ADRFError.PUSH_NOTIFICATION_NOT_SUPPORTED,
            501,
        ),
        UnsupportedOperationError: (A2ADRFError.UNSUPPORTED_OPERATION, 501),
    }

    error_type = type(error)
    json_rpc_code, _http_status = exception_map.get(error_type, (A2ADRFError.INTERNAL_ERROR, 500))

    return A2ADRFError(detail=str(error), json_rpc_code=json_rpc_code)


__all__ = [
    # DRF-specific
    "A2ADRFError",
    # Re-export from a2a-sdk
    "A2AError",
    "InternalError",
    "InvalidParamsError",
    "InvalidRequestError",
    "MethodNotFoundError",
    "PushNotificationNotSupportedError",
    "TaskNotCancelableError",
    "TaskNotFoundError",
    "UnsupportedOperationError",
    "a2a_exception_to_drf",
    "get_http_status",
]
