"""Throttling (rate limiting) for A2A-DRF."""

from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class A2ATaskSendThrottle(UserRateThrottle):
    """Rate limit for task submission (tasks/send)."""

    rate = "100/hour"
    scope = "a2a_task_send"


class A2AStreamThrottle(UserRateThrottle):
    """Rate limit for streaming endpoints."""

    rate = "30/minute"
    scope = "a2a_stream"


class A2ACancelThrottle(UserRateThrottle):
    """Stricter rate limit for cancellations."""

    rate = "10/hour"
    scope = "a2a_cancel"


class A2AQueryThrottle(UserRateThrottle):
    """Rate limit for task queries (tasks/get)."""

    rate = "300/hour"
    scope = "a2a_query"


class A2AAnonymousThrottle(AnonRateThrottle):
    """Rate limit for anonymous requests."""

    rate = "20/hour"
    scope = "a2a_anon"


class A2ARateThrottle(A2ATaskSendThrottle):
    """Backward-compatible default throttle alias."""


# Throttle map for different actions
THROTTLE_MAP = {
    "send": A2ATaskSendThrottle,
    "send_subscribe": A2AStreamThrottle,
    "get": A2AQueryThrottle,
    "cancel": A2ACancelThrottle,
    "stream": A2AStreamThrottle,
}
