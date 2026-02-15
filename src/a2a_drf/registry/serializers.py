"""DRF serializers for registry APIs."""

from __future__ import annotations

from rest_framework import serializers


class RegisterAgentSerializer(serializers.Serializer):
    """Payload for creating/upserting one registry agent."""

    agent_id = serializers.CharField(required=False)
    card_url = serializers.URLField(required=False)
    card = serializers.JSONField(required=False)

    source_type = serializers.ChoiceField(choices=["local", "external"], default="external")
    visibility = serializers.ChoiceField(choices=["public", "private", "team"], default="private")
    team = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    rpc_url = serializers.URLField(required=False, allow_null=True)
    stream_url = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    tags = serializers.ListField(child=serializers.CharField(), required=False, default=list)
    enabled = serializers.BooleanField(required=False, default=True)
    allowed_principals = serializers.ListField(
        child=serializers.CharField(), required=False, default=list
    )

    def validate(self, attrs):
        if not attrs.get("card") and not attrs.get("card_url"):
            raise serializers.ValidationError("Either `card` or `card_url` is required")
        return attrs


class UpdateAgentSerializer(serializers.Serializer):
    """Patch payload for mutable registry fields."""

    card = serializers.JSONField(required=False)
    card_url = serializers.URLField(required=False)
    rpc_url = serializers.URLField(required=False, allow_null=True)
    stream_url = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    visibility = serializers.ChoiceField(choices=["public", "private", "team"], required=False)
    team = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    tags = serializers.ListField(child=serializers.CharField(), required=False)
    enabled = serializers.BooleanField(required=False)
    status = serializers.ChoiceField(
        choices=["active", "unreachable", "stale", "disabled"],
        required=False,
    )
    allowed_principals = serializers.ListField(child=serializers.CharField(), required=False)


class AgentSerializer(serializers.Serializer):
    """Serialized registry agent response."""

    agent_id = serializers.CharField()
    name = serializers.CharField()
    description = serializers.CharField(allow_blank=True)

    source_type = serializers.CharField()
    card_url = serializers.CharField(allow_blank=True, allow_null=True)
    rpc_url = serializers.CharField(allow_blank=True, allow_null=True)
    stream_url = serializers.CharField(allow_blank=True, allow_null=True)

    agent_card_json = serializers.JSONField()

    visibility = serializers.CharField()
    team = serializers.CharField(allow_blank=True, allow_null=True)
    tags = serializers.ListField(child=serializers.CharField())

    status = serializers.CharField()
    enabled = serializers.BooleanField()

    created_by = serializers.CharField(allow_blank=True, allow_null=True)
    updated_by = serializers.CharField(allow_blank=True, allow_null=True)
    last_checked_at = serializers.CharField(allow_blank=True, allow_null=True)
    last_seen_ok_at = serializers.CharField(allow_blank=True, allow_null=True)
    created_at = serializers.CharField(allow_blank=True, allow_null=True)
    updated_at = serializers.CharField(allow_blank=True, allow_null=True)
