"""Django models for the registry subsystem."""

from __future__ import annotations

from typing import ClassVar

try:
    from django.db import models

    DJANGO_AVAILABLE = True
except ImportError:  # pragma: no cover
    DJANGO_AVAILABLE = False
    models = None  # type: ignore


class RegistryAgentModel(models.Model):
    """Registered local or third-party A2A agent."""

    SOURCE_CHOICES: ClassVar[tuple[tuple[str, str], ...]] = (
        ("local", "Local"),
        ("external", "External"),
    )
    VISIBILITY_CHOICES: ClassVar[tuple[tuple[str, str], ...]] = (
        ("public", "Public"),
        ("private", "Private"),
        ("team", "Team"),
    )
    STATUS_CHOICES: ClassVar[tuple[tuple[str, str], ...]] = (
        ("active", "Active"),
        ("unreachable", "Unreachable"),
        ("stale", "Stale"),
        ("disabled", "Disabled"),
    )

    agent_id = models.CharField(max_length=255, unique=True, db_index=True)
    name = models.CharField(max_length=255, db_index=True)
    description = models.TextField(blank=True, default="")

    source_type = models.CharField(max_length=16, choices=SOURCE_CHOICES, default="external")
    card_url = models.URLField(max_length=2048, null=True, blank=True)
    rpc_url = models.URLField(max_length=2048, null=True, blank=True)
    stream_url = models.URLField(max_length=2048, null=True, blank=True)

    agent_card_json = models.JSONField(default=dict)

    visibility = models.CharField(max_length=16, choices=VISIBILITY_CHOICES, default="private")
    team = models.CharField(max_length=255, null=True, blank=True, db_index=True)
    tags = models.JSONField(default=list)

    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="active", db_index=True)
    enabled = models.BooleanField(default=True, db_index=True)

    created_by = models.CharField(max_length=255, null=True, blank=True, db_index=True)
    updated_by = models.CharField(max_length=255, null=True, blank=True)

    last_checked_at = models.DateTimeField(null=True, blank=True, db_index=True)
    last_seen_ok_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "a2a_drf"
        db_table = "a2a_drf_registry_agents"
        ordering = ("name", "agent_id")
        indexes = (
            models.Index(fields=["visibility", "status"]),
            models.Index(fields=["source_type", "created_at"]),
        )


class RegistryAgentAccessModel(models.Model):
    """Explicit principal-based allow list for private agents."""

    agent = models.ForeignKey(RegistryAgentModel, on_delete=models.CASCADE, related_name="access_rows")
    principal = models.CharField(max_length=255, db_index=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = "a2a_drf"
        db_table = "a2a_drf_registry_agent_access"
        unique_together = (("agent", "principal"),)
        indexes = (models.Index(fields=["principal", "created_at"]),)


class RegistryAgentSnapshotModel(models.Model):
    """Historical snapshots of agent cards."""

    agent = models.ForeignKey(RegistryAgentModel, on_delete=models.CASCADE, related_name="snapshots")
    snapshot_source = models.CharField(max_length=32, default="manual")
    agent_card_json = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        app_label = "a2a_drf"
        db_table = "a2a_drf_registry_agent_snapshots"
        ordering = ("-created_at",)
