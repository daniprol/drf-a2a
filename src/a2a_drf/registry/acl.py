"""Access control helpers for registry visibility and mutation rules."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from a2a_drf.registry.types import RegistryPrincipalContext


def resolve_principal_context(
    request: Any,
    team_claim_resolver: Callable[[Any], list[str] | set[str] | tuple[str, ...]] | None = None,
) -> RegistryPrincipalContext:
    """Build principal context from DRF request object."""
    user = getattr(request, "user", None)
    is_authenticated = bool(getattr(user, "is_authenticated", False))
    is_staff = bool(getattr(user, "is_staff", False))

    user_id = str(getattr(user, "pk", "")) if is_authenticated and getattr(user, "pk", None) else None
    username = str(getattr(user, "get_username", lambda: "")()) if is_authenticated else None
    if username == "":
        username = str(getattr(user, "username", "")) if is_authenticated else None
    if username == "":
        username = None

    principals: set[str] = set()
    if not is_authenticated:
        principals.add("anonymous")
    if user_id:
        principals.add(f"user:{user_id}")
    if username:
        principals.add(f"username:{username}")

    groups = set()
    if is_authenticated and hasattr(user, "groups"):
        try:
            groups = {str(group.name) for group in user.groups.all()}
        except Exception:
            groups = set()

    for group in groups:
        principals.add(f"group:{group}")

    teams: set[str] = set()
    header = request.headers.get("X-A2A-Team", "") if hasattr(request, "headers") else ""
    if header:
        teams.update({part.strip() for part in header.split(",") if part.strip()})

    if team_claim_resolver is not None:
        try:
            resolved = team_claim_resolver(request)
            teams.update({str(value).strip() for value in resolved if str(value).strip()})
        except Exception:
            pass

    for team in teams:
        principals.add(f"team:{team}")

    return RegistryPrincipalContext(
        is_authenticated=is_authenticated,
        is_staff=is_staff,
        user_id=user_id,
        username=username,
        teams=teams,
        principals=principals,
    )


def can_read_agent(agent: dict[str, Any], principal: RegistryPrincipalContext, allowed: set[str]) -> bool:
    """Check whether principal can see an agent record."""
    visibility = str(agent.get("visibility", "private"))

    if principal.is_staff:
        return True

    if visibility == "public":
        return True

    owner = str(agent.get("created_by") or "")
    if owner == "anonymous" and not principal.is_authenticated:
        return True
    if owner and (owner == (principal.username or "") or owner == (principal.user_id or "")):
        return True

    if allowed and principal.principals.intersection(allowed):
        return True

    if visibility == "team":
        team = str(agent.get("team") or "")
        if team and team in principal.teams:
            return True

    return False


def can_write_agent(agent: dict[str, Any], principal: RegistryPrincipalContext) -> bool:
    """Check whether principal can mutate an agent record."""
    if principal.is_staff:
        return True

    owner = str(agent.get("created_by") or "")
    if owner == "anonymous" and not principal.is_authenticated:
        return True
    if not owner:
        return False

    return owner == (principal.username or "") or owner == (principal.user_id or "")
