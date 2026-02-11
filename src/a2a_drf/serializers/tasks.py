"""Task-related serializers for A2A protocol."""

from typing import Any, Dict, List, Optional
from rest_framework import serializers


class MessagePartSerializer(serializers.Serializer):
    """Serializer for message parts (text, file, data)."""

    type = serializers.ChoiceField(choices=["text", "file", "data"], required=True)
    text = serializers.CharField(required=False)
    file = serializers.DictField(required=False)
    data = serializers.DictField(required=False)
    metadata = serializers.DictField(required=False, default=dict)

    def validate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate that the correct fields are present based on type."""
        part_type = data.get("type")

        if part_type == "text" and "text" not in data:
            raise serializers.ValidationError("Text parts must have 'text' field")
        elif part_type == "file" and "file" not in data:
            raise serializers.ValidationError("File parts must have 'file' field")
        elif part_type == "data" and "data" not in data:
            raise serializers.ValidationError("Data parts must have 'data' field")

        return data


class MessageSerializer(serializers.Serializer):
    """Serializer for A2A messages."""

    role = serializers.ChoiceField(choices=["user", "agent"], required=True)
    parts = MessagePartSerializer(many=True, required=True)
    metadata = serializers.DictField(required=False, default=dict)


class TaskSendSerializer(serializers.Serializer):
    """Serializer for tasks/send requests."""

    id = serializers.CharField(required=False)
    message = MessageSerializer(required=True)
    context_id = serializers.CharField(required=False)
    push_notification = serializers.DictField(required=False)
    metadata = serializers.DictField(required=False, default=dict)


class TaskQuerySerializer(serializers.Serializer):
    """Serializer for task queries (get, cancel, resubscribe)."""

    id = serializers.CharField(required=True)
    context_id = serializers.CharField(required=False)
    metadata = serializers.DictField(required=False, default=dict)


class TaskStatusSerializer(serializers.Serializer):
    """Serializer for task status."""

    state = serializers.ChoiceField(
        choices=[
            "submitted",
            "working",
            "input-required",
            "completed",
            "canceled",
            "failed",
            "unknown",
        ],
        required=True,
    )
    message = MessageSerializer(required=False)
    progress = serializers.FloatField(required=False, min_value=0, max_value=100)
    metadata = serializers.DictField(required=False, default=dict)
    timestamp = serializers.DateTimeField(required=False)


class ArtifactSerializer(serializers.Serializer):
    """Serializer for task artifacts."""

    name = serializers.CharField(required=False)
    description = serializers.CharField(required=False)
    parts = MessagePartSerializer(many=True, required=True)
    index = serializers.IntegerField(required=False, min_value=0)
    append = serializers.BooleanField(required=False, default=False)
    last_chunk = serializers.BooleanField(required=False, default=True)
    metadata = serializers.DictField(required=False, default=dict)


class TaskSerializer(serializers.Serializer):
    """Serializer for full task representation."""

    id = serializers.CharField(required=True)
    context_id = serializers.CharField(required=False)
    status = TaskStatusSerializer(required=True)
    artifacts = ArtifactSerializer(many=True, required=False, default=list)
    history = MessageSerializer(many=True, required=False)
    metadata = serializers.DictField(required=False, default=dict)


class PushNotificationConfigSerializer(serializers.Serializer):
    """Serializer for push notification configuration."""

    url = serializers.URLField(required=True)
    token = serializers.CharField(required=False)
    authentication = serializers.DictField(required=False)


class TaskPushNotificationSetSerializer(serializers.Serializer):
    """Serializer for tasks/pushNotification/set."""

    id = serializers.CharField(required=True)
    push_notification = PushNotificationConfigSerializer(required=True)


class TaskPushNotificationGetSerializer(serializers.Serializer):
    """Serializer for tasks/pushNotification/get."""

    id = serializers.CharField(required=True)


class TaskPushNotificationListSerializer(serializers.Serializer):
    """Serializer for tasks/pushNotification/list."""

    context_id = serializers.CharField(required=False)


class TaskPushNotificationDeleteSerializer(serializers.Serializer):
    """Serializer for tasks/pushNotification/delete."""

    id = serializers.CharField(required=True)


class TaskResubscribeSerializer(serializers.Serializer):
    """Serializer for tasks/resubscribe requests."""

    id = serializers.CharField(required=True)
    context_id = serializers.CharField(required=False)
    metadata = serializers.DictField(required=False, default=dict)
