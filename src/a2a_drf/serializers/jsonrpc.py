"""JSON-RPC serializers for A2A protocol."""

from typing import Any, Dict, List, Optional
from rest_framework import serializers


class JSONRPCRequestSerializer(serializers.Serializer):
    """Serializer for JSON-RPC 2.0 requests."""

    jsonrpc = serializers.ChoiceField(choices=["2.0"], default="2.0")
    method = serializers.CharField(required=True)
    params = serializers.DictField(required=False, default=dict)
    id = serializers.CharField(required=False, allow_null=True)

    def validate_method(self, value: str) -> str:
        """Validate A2A method names."""
        valid_methods = {
            "tasks/send",
            "tasks/sendSubscribe",
            "tasks/get",
            "tasks/cancel",
            "tasks/resubscribe",
            "tasks/pushNotification/set",
            "tasks/pushNotification/get",
            "tasks/pushNotification/list",
            "tasks/pushNotification/delete",
        }
        if value not in valid_methods:
            raise serializers.ValidationError(f"Invalid method: {value}")
        return value


class JSONRPCResponseSerializer(serializers.Serializer):
    """Serializer for JSON-RPC 2.0 responses."""

    jsonrpc = serializers.ChoiceField(choices=["2.0"], default="2.0")
    result = serializers.DictField(required=False)
    error = serializers.DictField(required=False)
    id = serializers.CharField(required=False, allow_null=True)

    def validate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Ensure either result or error is present, not both."""
        has_result = "result" in data
        has_error = "error" in data

        if has_result and has_error:
            raise serializers.ValidationError("Cannot have both result and error")
        if not has_result and not has_error:
            raise serializers.ValidationError("Must have either result or error")

        return data


class JSONRPCErrorSerializer(serializers.Serializer):
    """Serializer for JSON-RPC 2.0 error objects."""

    code = serializers.IntegerField(required=True)
    message = serializers.CharField(required=True)
    data = serializers.DictField(required=False)
