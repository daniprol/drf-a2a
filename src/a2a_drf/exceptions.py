"""Custom exceptions for A2A-DRF."""

from rest_framework.exceptions import APIException


class A2AException(APIException):
    """Base A2A exception."""

    status_code = 500
    default_code = -32603
    default_detail = "Internal error"


class A2AParseError(A2AException):
    """Invalid JSON was received by the server."""

    status_code = 400
    default_code = -32700
    default_detail = "Parse error"


class A2AInvalidRequest(A2AException):
    """The JSON sent is not a valid Request object."""

    status_code = 400
    default_code = -32600
    default_detail = "Invalid Request"


class A2AMethodNotFound(A2AException):
    """The method does not exist / is not available."""

    status_code = 404
    default_code = -32601
    default_detail = "Method not found"


class A2AInvalidParams(A2AException):
    """Invalid method parameter(s)."""

    status_code = 400
    default_code = -32602
    default_detail = "Invalid params"


class A2AInternalError(A2AException):
    """Internal JSON-RPC error."""

    status_code = 500
    default_code = -32603
    default_detail = "Internal error"


class A2ATaskNotFound(A2AException):
    """Task not found."""

    status_code = 404
    default_code = -32001
    default_detail = "Task not found"


class A2ATaskCancelFailed(A2AException):
    """Failed to cancel task."""

    status_code = 409
    default_code = -32002
    default_detail = "Task cancel failed"


class A2AServerError(A2AException):
    """Reserved for implementation-defined server-errors."""

    status_code = 500
    default_code = -32000
    default_detail = "Server error"


# Map exception classes to error codes
ERROR_CODE_MAP = {
    A2AParseError: -32700,
    A2AInvalidRequest: -32600,
    A2AMethodNotFound: -32601,
    A2AInvalidParams: -32602,
    A2AInternalError: -32603,
    A2ATaskNotFound: -32001,
    A2ATaskCancelFailed: -32002,
}


def get_error_code(exception: A2AException) -> int:
    """Get JSON-RPC error code for exception."""
    return getattr(exception, "default_code", -32603)


def get_http_status(code: int) -> int:
    """Map JSON-RPC error code to HTTP status code."""
    status_map = {
        -32700: 400,  # Parse error
        -32600: 400,  # Invalid request
        -32601: 404,  # Method not found
        -32602: 400,  # Invalid params
        -32603: 500,  # Internal error
        -32001: 404,  # Task not found
        -32002: 409,  # Task cancel failed
    }
    return status_map.get(code, 500)
