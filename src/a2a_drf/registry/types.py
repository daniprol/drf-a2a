"""Types and constants for the A2A registry subsystem."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

RegistrySourceType = Literal["local", "external"]
RegistryVisibility = Literal["public", "private", "team"]
RegistryStatus = Literal["active", "unreachable", "stale", "disabled"]


@dataclass(slots=True)
class RegistryPrincipalContext:
    """Authorization context derived from the incoming request."""

    is_authenticated: bool = False
    is_staff: bool = False
    user_id: str | None = None
    username: str | None = None
    teams: set[str] = field(default_factory=set)
    principals: set[str] = field(default_factory=set)


RegistryAgentRecord = dict[str, Any]
