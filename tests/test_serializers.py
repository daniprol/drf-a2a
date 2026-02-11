"""Tests for A2A-DRF serializers."""

import pytest
from a2a_drf.serializers.jsonrpc import JSONRPCRequestSerializer
from a2a_drf.serializers.tasks import TaskSendSerializer


class TestJSONRPCRequestSerializer:
    """Test JSON-RPC request serializer."""

    def test_valid_request(self):
        """Test valid JSON-RPC request."""
        data = {
            "jsonrpc": "2.0",
            "method": "tasks/send",
            "params": {"id": "task-001"},
            "id": "req-1",
        }
        serializer = JSONRPCRequestSerializer(data=data)
        assert serializer.is_valid()

    def test_invalid_method(self):
        """Test invalid method name."""
        data = {"jsonrpc": "2.0", "method": "invalid/method", "id": "req-1"}
        serializer = JSONRPCRequestSerializer(data=data)
        assert not serializer.is_valid()
        assert "method" in serializer.errors


class TestTaskSendSerializer:
    """Test task send serializer."""

    def test_valid_task(self):
        """Test valid task send request."""
        data = {
            "id": "task-001",
            "message": {"role": "user", "parts": [{"type": "text", "text": "Hello"}]},
        }
        serializer = TaskSendSerializer(data=data)
        assert serializer.is_valid()

    def test_missing_message(self):
        """Test task without message."""
        data = {"id": "task-001"}
        serializer = TaskSendSerializer(data=data)
        assert not serializer.is_valid()
        assert "message" in serializer.errors
