"""Django ORM-backed storage for registry data."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from asgiref.sync import sync_to_async

try:
    from django.db import transaction

    DJANGO_AVAILABLE = True
except ImportError:  # pragma: no cover
    DJANGO_AVAILABLE = False
    transaction = None  # type: ignore

from a2a_drf.registry.models import (
    RegistryAgentAccessModel,
    RegistryAgentModel,
    RegistryAgentSnapshotModel,
)
from a2a_drf.registry.storage.base import RegistryStorage


class DjangoRegistryStorage(RegistryStorage):
    """Registry storage implementation backed by Django ORM."""

    def __init__(self, model_class=None):
        if not DJANGO_AVAILABLE:
            raise ImportError("Django is required for DjangoRegistryStorage")
        self.model_class = model_class or RegistryAgentModel

    @staticmethod
    def _to_dict(obj: RegistryAgentModel) -> dict[str, Any]:
        return {
            "agent_id": obj.agent_id,
            "name": obj.name,
            "description": obj.description,
            "source_type": obj.source_type,
            "card_url": obj.card_url,
            "rpc_url": obj.rpc_url,
            "stream_url": obj.stream_url,
            "agent_card_json": obj.agent_card_json or {},
            "visibility": obj.visibility,
            "team": obj.team,
            "tags": obj.tags or [],
            "status": obj.status,
            "enabled": obj.enabled,
            "created_by": obj.created_by,
            "updated_by": obj.updated_by,
            "last_checked_at": obj.last_checked_at.isoformat() if obj.last_checked_at else None,
            "last_seen_ok_at": obj.last_seen_ok_at.isoformat() if obj.last_seen_ok_at else None,
            "created_at": obj.created_at.isoformat() if obj.created_at else None,
            "updated_at": obj.updated_at.isoformat() if obj.updated_at else None,
        }

    @sync_to_async
    def upsert_agent(self, agent: dict[str, Any]) -> dict[str, Any]:
        defaults = {
            "name": agent.get("name") or agent["agent_id"],
            "description": agent.get("description", ""),
            "source_type": agent.get("source_type", "external"),
            "card_url": agent.get("card_url"),
            "rpc_url": agent.get("rpc_url"),
            "stream_url": agent.get("stream_url"),
            "agent_card_json": agent.get("agent_card_json") or {},
            "visibility": agent.get("visibility", "private"),
            "team": agent.get("team"),
            "tags": agent.get("tags") or [],
            "status": agent.get("status", "active"),
            "enabled": bool(agent.get("enabled", True)),
            "created_by": agent.get("created_by"),
            "updated_by": agent.get("updated_by"),
        }

        last_checked_at = agent.get("last_checked_at")
        if last_checked_at is not None:
            defaults["last_checked_at"] = self._coerce_dt(last_checked_at)

        last_seen_ok_at = agent.get("last_seen_ok_at")
        if last_seen_ok_at is not None:
            defaults["last_seen_ok_at"] = self._coerce_dt(last_seen_ok_at)

        obj, _created = self.model_class.objects.update_or_create(
            agent_id=agent["agent_id"],
            defaults=defaults,
        )
        return self._to_dict(obj)

    @staticmethod
    def _coerce_dt(value: str | datetime) -> datetime:
        if isinstance(value, datetime):
            return value
        return datetime.fromisoformat(value)

    @sync_to_async
    def get_agent(self, agent_id: str) -> dict[str, Any] | None:
        try:
            obj = self.model_class.objects.get(agent_id=agent_id)
        except self.model_class.DoesNotExist:
            return None
        return self._to_dict(obj)

    @sync_to_async
    def list_agents(self) -> list[dict[str, Any]]:
        return [self._to_dict(obj) for obj in self.model_class.objects.all().order_by("name", "agent_id")]

    @sync_to_async
    def delete_agent(self, agent_id: str) -> bool:
        deleted, _ = self.model_class.objects.filter(agent_id=agent_id).delete()
        return bool(deleted)

    @sync_to_async
    def save_snapshot(
        self,
        agent_id: str,
        agent_card_json: dict[str, Any],
        snapshot_source: str,
    ) -> None:
        try:
            obj = self.model_class.objects.get(agent_id=agent_id)
        except self.model_class.DoesNotExist:
            return

        RegistryAgentSnapshotModel.objects.create(
            agent=obj,
            snapshot_source=snapshot_source,
            agent_card_json=agent_card_json,
        )

    @sync_to_async
    def replace_access(self, agent_id: str, principals: list[str]) -> None:
        try:
            obj = self.model_class.objects.get(agent_id=agent_id)
        except self.model_class.DoesNotExist:
            return

        principal_values = sorted({value.strip() for value in principals if value.strip()})

        with transaction.atomic():
            RegistryAgentAccessModel.objects.filter(agent=obj).delete()
            RegistryAgentAccessModel.objects.bulk_create(
                [RegistryAgentAccessModel(agent=obj, principal=principal) for principal in principal_values]
            )

    @sync_to_async
    def get_access(self, agent_id: str) -> set[str]:
        rows = RegistryAgentAccessModel.objects.filter(agent__agent_id=agent_id).values_list(
            "principal", flat=True
        )
        return set(rows)

    @sync_to_async
    def list_extensions(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        queryset = self.model_class.objects.all().only("agent_card_json")
        for obj in queryset:
            card = obj.agent_card_json or {}
            for extension in card.get("extensions", []) or []:
                uri = extension.get("uri") if isinstance(extension, dict) else None
                if uri:
                    counts[str(uri)] = counts.get(str(uri), 0) + 1
        return counts
