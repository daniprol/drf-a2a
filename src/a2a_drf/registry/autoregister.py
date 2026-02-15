"""Helpers to auto-register local A2A routes into the registry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from asgiref.sync import async_to_sync
from django.utils.text import slugify

from a2a_drf.registry.factories import create_registry_service
from a2a_drf.registry.types import RegistryPrincipalContext
from a2a_drf.settings import get_a2a_settings


@dataclass(slots=True)
class SyncReport:
    """Outcome summary for registry synchronization."""

    created_or_updated: int = 0
    skipped: int = 0
    errors: list[str] | None = None


def autoregister_local_agents(
    mapping: dict[str, type[Any]],
    *,
    base_url: str | None = None,
    visibility: str | None = None,
    overwrite: bool = True,
) -> None:
    """Register local `create_a2a_router` mappings into the registry."""
    sync_local_agents(
        mapping,
        base_url=base_url,
        visibility=visibility,
        overwrite=overwrite,
        dry_run=False,
    )


def sync_local_agents(
    mapping: dict[str, type[Any]],
    *,
    base_url: str | None = None,
    visibility: str | None = None,
    overwrite: bool = True,
    dry_run: bool = False,
) -> SyncReport:
    """Sync local mappings into registry and return a summary."""
    settings = get_a2a_settings()
    service = create_registry_service()

    resolved_base_url = (base_url or settings.REGISTRY_PUBLIC_BASE_URL or "").rstrip("/")
    if not resolved_base_url:
        raise ValueError(
            "`base_url` is required (or set A2A_DRF['REGISTRY_PUBLIC_BASE_URL']) "
            "to auto-register local agents."
        )

    resolved_visibility = visibility or settings.REGISTRY_DEFAULT_VISIBILITY
    report = SyncReport(created_or_updated=0, skipped=0, errors=[])

    principal = RegistryPrincipalContext(
        is_authenticated=True,
        is_staff=True,
        user_id="system",
        username="system",
        teams=set(),
        principals={"user:system", "username:system"},
    )

    for prefix, viewset in mapping.items():
        route = prefix.strip("/")
        card = getattr(viewset, "agent_card", None)
        if card is None:
            report.skipped += 1
            continue

        base = f"{resolved_base_url}/{route}".rstrip("/") + "/"
        payload = {
            "source_type": "local",
            "visibility": resolved_visibility,
            "card": card.model_dump(by_alias=True, mode="json"),
            "card_url": f"{base}card/",
            "rpc_url": f"{base}rpc/",
            "stream_url": f"{base}{{task_id}}/stream/",
            "tags": ["local"],
        }
        derived_id = slugify(str(payload["card"].get("name") or route))
        if derived_id:
            payload["agent_id"] = derived_id

        if dry_run:
            report.created_or_updated += 1
            continue

        try:
            existing = async_to_sync(service.storage.get_agent)(derived_id) if derived_id else None
            if existing is not None and not overwrite:
                report.skipped += 1
                continue

            async_to_sync(service.register_agent)(
                payload,
                actor="system",
                principal=principal,
                snapshot_source="autoregister",
            )
            report.created_or_updated += 1
        except Exception as exc:  # pragma: no cover - best effort sync helper
            report.errors.append(f"{route}: {exc}")

    return report
