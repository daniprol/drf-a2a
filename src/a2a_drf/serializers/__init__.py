"""Serializers package for A2A-DRF."""

from a2a_drf.serializers.jsonrpc import (
    JSONRPCRequestSerializer,
    JSONRPCResponseSerializer,
    JSONRPCErrorSerializer,
)
from a2a_drf.serializers.tasks import (
    MessageSerializer,
    MessagePartSerializer,
    TaskSendSerializer,
    TaskQuerySerializer,
    TaskStatusSerializer,
    ArtifactSerializer,
    TaskSerializer,
    PushNotificationConfigSerializer,
    TaskPushNotificationSetSerializer,
    TaskPushNotificationGetSerializer,
    TaskPushNotificationListSerializer,
    TaskPushNotificationDeleteSerializer,
    TaskResubscribeSerializer,
)
from a2a_drf.serializers.agent import (
    AgentCardSerializer,
    AgentSkillSerializer,
    AgentCapabilitiesSerializer,
    AgentProviderSerializer,
    AgentAuthenticationSerializer,
)

__all__ = [
    # JSON-RPC
    "JSONRPCRequestSerializer",
    "JSONRPCResponseSerializer",
    "JSONRPCErrorSerializer",
    # Tasks
    "MessageSerializer",
    "MessagePartSerializer",
    "TaskSendSerializer",
    "TaskQuerySerializer",
    "TaskStatusSerializer",
    "ArtifactSerializer",
    "TaskSerializer",
    "PushNotificationConfigSerializer",
    "TaskPushNotificationSetSerializer",
    "TaskPushNotificationGetSerializer",
    "TaskPushNotificationListSerializer",
    "TaskPushNotificationDeleteSerializer",
    "TaskResubscribeSerializer",
    # Agent
    "AgentCardSerializer",
    "AgentSkillSerializer",
    "AgentCapabilitiesSerializer",
    "AgentProviderSerializer",
    "AgentAuthenticationSerializer",
]
