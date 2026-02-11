"""JSON-RPC utilities for A2A requests.

While we use a2a-sdk pydantic models for validation, this module provides
minimal utilities for JSON-RPC request/response structure.
"""

import json
from typing import Any


def parse_json_rpc_request(data: bytes) -> dict[str, Any]:
    """Parse and validate JSON-RPC 2.0 request structure.

    Args:
        data: Raw JSON bytes from request body.

    Returns:
        Parsed request dictionary.

    Raises:
        ValueError: If invalid JSON-RPC structure.
    """
    try:
        parsed = json.loads(data.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ValueError(f"Invalid JSON: {e}") from e

    # Basic JSON-RPC 2.0 validation
    if not isinstance(parsed, dict):
        raise ValueError("Request must be a JSON object")

    if parsed.get("jsonrpc") != "2.0":
        raise ValueError("Only JSON-RPC 2.0 is supported")

    if "method" not in parsed:
        raise ValueError("Request must include 'method' field")
    if not isinstance(parsed.get("method"), str):
        raise ValueError("Request field 'method' must be a string")

    if "id" in parsed and parsed["id"] is not None and not isinstance(parsed["id"], (str, int)):
        raise ValueError("Request field 'id' must be a string, integer, or null")

    return parsed


def build_json_rpc_response(result: Any, request_id: Any = None) -> dict[str, Any]:
    """Build JSON-RPC 2.0 success response.

    Args:
        result: The result data.
        request_id: The request ID (from original request).

    Returns:
        JSON-RPC response dictionary.
    """
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "result": result,
    }


def build_json_rpc_error(code: int, message: str, request_id: Any = None, data: Any = None) -> dict[str, Any]:
    """Build JSON-RPC 2.0 error response.

    Args:
        code: Error code (standard JSON-RPC or custom).
        message: Error message.
        request_id: The request ID (from original request).
        data: Optional error data.

    Returns:
        JSON-RPC error response dictionary.
    """
    error = {
        "code": code,
        "message": message,
    }

    if data is not None:
        error["data"] = data

    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": error,
    }


# Standard JSON-RPC error codes
JSONRPC_PARSE_ERROR = -32700
JSONRPC_INVALID_REQUEST = -32600
JSONRPC_METHOD_NOT_FOUND = -32601
JSONRPC_INVALID_PARAMS = -32602
JSONRPC_INTERNAL_ERROR = -32603

# Custom A2A error codes
ERROR_TASK_NOT_FOUND = -32001
ERROR_TASK_NOT_CANCELABLE = -32002
ERROR_PUSH_NOTIFICATION_NOT_SUPPORTED = -32003
ERROR_UNSUPPORTED_OPERATION = -32004


__all__ = [
    "ERROR_PUSH_NOTIFICATION_NOT_SUPPORTED",
    "ERROR_TASK_NOT_CANCELABLE",
    "ERROR_TASK_NOT_FOUND",
    "ERROR_UNSUPPORTED_OPERATION",
    "JSONRPC_INTERNAL_ERROR",
    "JSONRPC_INVALID_PARAMS",
    "JSONRPC_INVALID_REQUEST",
    "JSONRPC_METHOD_NOT_FOUND",
    "JSONRPC_PARSE_ERROR",
    "build_json_rpc_error",
    "build_json_rpc_response",
    "parse_json_rpc_request",
]
