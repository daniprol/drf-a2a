"""Type re-exports from `a2a-sdk`.

This module intentionally provides compatibility aliases for older naming
conventions used by previous a2a-drf examples and documentation.
"""

from a2a.types import (
    A2ABaseModel,
    A2AError,
    A2ARequest,
    AgentCapabilities,
    AgentCard,
    AgentExtension,
    AgentProvider,
    AgentSkill,
    Artifact,
    CancelTaskRequest,
    CancelTaskResponse,
    DataPart,
    DeleteTaskPushNotificationConfigRequest,
    DeleteTaskPushNotificationConfigResponse,
    FilePart,
    GetTaskPushNotificationConfigRequest,
    GetTaskPushNotificationConfigResponse,
    GetTaskRequest,
    GetTaskResponse,
    InternalError,
    InvalidParamsError,
    InvalidRequestError,
    JSONRPCErrorResponse,
    JSONRPCResponse,
    ListTaskPushNotificationConfigRequest,
    ListTaskPushNotificationConfigResponse,
    Message,
    MethodNotFoundError,
    Part,
    PushNotificationAuthenticationInfo,
    PushNotificationConfig,
    PushNotificationNotSupportedError,
    SendMessageRequest,
    SendMessageResponse,
    SetTaskPushNotificationConfigRequest,
    SetTaskPushNotificationConfigResponse,
    Task,
    TaskArtifactUpdateEvent,
    TaskNotCancelableError,
    TaskNotFoundError,
    TaskPushNotificationConfig,
    TaskResubscriptionRequest,
    TaskState,
    TaskStatus,
    TaskStatusUpdateEvent,
    TextPart,
    UnsupportedOperationError,
)

# Backward-compatible aliases for older a2a-sdk naming.
AgentAuthentication = None
SendTaskRequest = SendMessageRequest
SendTaskResponse = SendMessageResponse
SetTaskPushNotificationRequest = SetTaskPushNotificationConfigRequest
GetTaskPushNotificationRequest = GetTaskPushNotificationConfigRequest
DeleteTaskPushNotificationRequest = DeleteTaskPushNotificationConfigRequest
SetTaskPushNotificationResponse = SetTaskPushNotificationConfigResponse
GetTaskPushNotificationResponse = GetTaskPushNotificationConfigResponse
DeleteTaskPushNotificationResponse = DeleteTaskPushNotificationConfigResponse
ListTaskPushNotificationRequest = ListTaskPushNotificationConfigRequest
ListTaskPushNotificationResponse = ListTaskPushNotificationConfigResponse
PushNotificationToken = PushNotificationAuthenticationInfo
ContentType = str
FileContent = dict

__all__ = [
    "A2ABaseModel",
    "A2AError",
    "A2ARequest",
    "AgentAuthentication",
    "AgentCapabilities",
    "AgentCard",
    "AgentExtension",
    "AgentProvider",
    "AgentSkill",
    "Artifact",
    "CancelTaskRequest",
    "CancelTaskResponse",
    "ContentType",
    "DataPart",
    "DeleteTaskPushNotificationConfigRequest",
    "DeleteTaskPushNotificationConfigResponse",
    "DeleteTaskPushNotificationRequest",
    "DeleteTaskPushNotificationResponse",
    "FileContent",
    "FilePart",
    "GetTaskPushNotificationConfigRequest",
    "GetTaskPushNotificationConfigResponse",
    "GetTaskPushNotificationRequest",
    "GetTaskPushNotificationResponse",
    "GetTaskRequest",
    "GetTaskResponse",
    "InternalError",
    "InvalidParamsError",
    "InvalidRequestError",
    "JSONRPCErrorResponse",
    "JSONRPCResponse",
    "ListTaskPushNotificationConfigRequest",
    "ListTaskPushNotificationConfigResponse",
    "ListTaskPushNotificationRequest",
    "ListTaskPushNotificationResponse",
    "Message",
    "MethodNotFoundError",
    "Part",
    "PushNotificationConfig",
    "PushNotificationNotSupportedError",
    "PushNotificationToken",
    "SendMessageRequest",
    "SendMessageResponse",
    "SendTaskRequest",
    "SendTaskResponse",
    "SetTaskPushNotificationConfigRequest",
    "SetTaskPushNotificationConfigResponse",
    "SetTaskPushNotificationRequest",
    "SetTaskPushNotificationResponse",
    "Task",
    "TaskArtifactUpdateEvent",
    "TaskNotCancelableError",
    "TaskNotFoundError",
    "TaskPushNotificationConfig",
    "TaskResubscriptionRequest",
    "TaskState",
    "TaskStatus",
    "TaskStatusUpdateEvent",
    "TextPart",
    "UnsupportedOperationError",
]
