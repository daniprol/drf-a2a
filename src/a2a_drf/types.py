"""Type definitions and re-exports from a2a-sdk.

This module re-exports all A2A types from the official a2a-sdk package,
providing a single import location for all A2A-related types.

All types are pydantic v2 models with automatic camelCase/snake_case conversion.
"""

# Re-export all A2A types from a2a-sdk
from a2a.types import (
    # Agent types
    AgentCard,
    AgentSkill,
    AgentCapabilities,
    AgentAuthentication,
    AgentProvider,
    AgentExtension,
    # Task types
    Task,
    TaskStatus,
    TaskState,
    # Message types
    Message,
    Part,
    TextPart,
    FilePart,
    DataPart,
    FileContent,
    # Artifact types
    Artifact,
    # Push notification types
    PushNotificationConfig,
    PushNotificationToken,
    TaskPushNotificationConfig,
    # JSON-RPC request types
    A2ARequest,
    SendTaskRequest,
    GetTaskRequest,
    CancelTaskRequest,
    SetTaskPushNotificationRequest,
    GetTaskPushNotificationRequest,
    DeleteTaskPushNotificationRequest,
    TaskResubscriptionRequest,
    # JSON-RPC response types
    JSONRPCResponse,
    SendTaskResponse,
    GetTaskResponse,
    CancelTaskResponse,
    SetTaskPushNotificationResponse,
    GetTaskPushNotificationResponse,
    DeleteTaskPushNotificationResponse,
    JSONRPCErrorResponse,
    # Event types
    TaskStatusUpdateEvent,
    TaskArtifactUpdateEvent,
    # Internal types
    InternalError,
    InvalidRequestError,
    MethodNotFoundError,
    InvalidParamsError,
    A2AError,
    TaskNotFoundError,
    TaskNotCancelableError,
    PushNotificationNotSupportedError,
    UnsupportedOperationError,
    ContentType,
    # Base model
    A2ABaseModel,
)

# Define what should be imported with `from a2a_drf.types import *`
__all__ = [
    # Agent types
    "AgentCard",
    "AgentSkill",
    "AgentCapabilities",
    "AgentAuthentication",
    "AgentProvider",
    "AgentExtension",
    # Task types
    "Task",
    "TaskStatus",
    "TaskState",
    # Message types
    "Message",
    "Part",
    "TextPart",
    "FilePart",
    "DataPart",
    "FileContent",
    # Artifact types
    "Artifact",
    # Push notification types
    "PushNotificationConfig",
    "PushNotificationToken",
    "TaskPushNotificationConfig",
    # JSON-RPC request types
    "A2ARequest",
    "SendTaskRequest",
    "GetTaskRequest",
    "CancelTaskRequest",
    "SetTaskPushNotificationRequest",
    "GetTaskPushNotificationRequest",
    "DeleteTaskPushNotificationRequest",
    "TaskResubscriptionRequest",
    # JSON-RPC response types
    "JSONRPCResponse",
    "SendTaskResponse",
    "GetTaskResponse",
    "CancelTaskResponse",
    "SetTaskPushNotificationResponse",
    "GetTaskPushNotificationResponse",
    "DeleteTaskPushNotificationResponse",
    "JSONRPCErrorResponse",
    # Event types
    "TaskStatusUpdateEvent",
    "TaskArtifactUpdateEvent",
    # Error types
    "InternalError",
    "InvalidRequestError",
    "MethodNotFoundError",
    "InvalidParamsError",
    "A2AError",
    "TaskNotFoundError",
    "TaskNotCancelableError",
    "PushNotificationNotSupportedError",
    "UnsupportedOperationError",
    # Other types
    "ContentType",
    "A2ABaseModel",
]
