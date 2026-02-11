"""Agent card serializers for A2A protocol."""

from typing import Any, Dict, List, Optional
from rest_framework import serializers


class AgentProviderSerializer(serializers.Serializer):
    """Serializer for agent provider information."""

    organization = serializers.CharField(required=True)
    url = serializers.URLField(required=False)


class AgentCapabilitiesSerializer(serializers.Serializer):
    """Serializer for agent capabilities."""

    streaming = serializers.BooleanField(default=False)
    pushNotifications = serializers.BooleanField(default=False)
    stateTransitionHistory = serializers.BooleanField(default=False)


class AgentAuthenticationSerializer(serializers.Serializer):
    """Serializer for agent authentication schemes."""

    schemes = serializers.ListField(child=serializers.CharField(), required=True)
    credentials = serializers.CharField(required=False)


class AgentSkillSerializer(serializers.Serializer):
    """Serializer for agent skills."""

    id = serializers.CharField(required=True)
    name = serializers.CharField(required=True)
    description = serializers.CharField(required=False)
    tags = serializers.ListField(child=serializers.CharField(), required=False, default=list)
    examples = serializers.ListField(child=serializers.CharField(), required=False, default=list)
    inputModes = serializers.ListField(child=serializers.CharField(), required=False)
    outputModes = serializers.ListField(child=serializers.CharField(), required=False)


class AgentCardSerializer(serializers.Serializer):
    """Serializer for agent card (/.well-known/agent.json)."""

    name = serializers.CharField(required=True)
    description = serializers.CharField(required=False)
    url = serializers.URLField(required=True)
    provider = AgentProviderSerializer(required=False)
    version = serializers.CharField(required=True)
    documentationUrl = serializers.URLField(required=False)
    capabilities = AgentCapabilitiesSerializer(required=True)
    defaultInputModes = serializers.ListField(
        child=serializers.CharField(), default=lambda: ["text"]
    )
    defaultOutputModes = serializers.ListField(
        child=serializers.CharField(), default=lambda: ["text"]
    )
    skills = AgentSkillSerializer(many=True, required=True)
    authentication = AgentAuthenticationSerializer(required=False)
    iconUrl = serializers.URLField(required=False)
    icon = serializers.DictField(required=False)

    def validate_skills(self, value: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Ensure at least one skill is provided."""
        if not value:
            raise serializers.ValidationError("At least one skill is required")
        return value


class AgentCardRequestSerializer(serializers.Serializer):
    """Serializer for agent card request (if needed for dynamic cards)."""

    client_id = serializers.CharField(required=False)
    client_version = serializers.CharField(required=False)
    requested_skills = serializers.ListField(child=serializers.CharField(), required=False)
