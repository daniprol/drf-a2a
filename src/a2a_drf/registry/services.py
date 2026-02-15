"""Service layer for registry operations and gateway orchestration."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse
from uuid import uuid4

import httpx
from a2a.types import AgentCard
from django.utils.text import slugify

from a2a_drf.registry.acl import can_read_agent, can_write_agent
from a2a_drf.registry.embeddings.base import EmbeddingBackend
from a2a_drf.registry.exceptions import (
    RegistryNotFoundError,
    RegistryPermissionError,
    RegistryValidationError,
)
from a2a_drf.registry.search import lexical_score, merge_scores
from a2a_drf.registry.storage.base import RegistryStorage
from a2a_drf.registry.types import RegistryPrincipalContext
from a2a_drf.registry.vector.base import VectorIndexBackend


class RegistryService:
    """Business logic for registry create/discover/update workflows."""

    def __init__(
        self,
        storage: RegistryStorage,
        *,
        vector_index: VectorIndexBackend | None = None,
        embedding_backend: EmbeddingBackend | None = None,
        max_card_bytes: int = 1_000_000,
        allowed_schemes: list[str] | None = None,
        allow_insecure_localhost: bool = True,
        default_visibility: str = "private",
        lexical_weight: float = 0.7,
        vector_weight: float = 0.3,
    ):
        self.storage = storage
        self.vector_index = vector_index
        self.embedding_backend = embedding_backend
        self.max_card_bytes = max_card_bytes
        self.allowed_schemes = set(allowed_schemes or ["https"])
        self.allow_insecure_localhost = allow_insecure_localhost
        self.default_visibility = default_visibility
        self.lexical_weight = lexical_weight
        self.vector_weight = vector_weight

    async def register_agent(
        self,
        payload: dict[str, Any],
        *,
        actor: str | None,
        principal: RegistryPrincipalContext,
        snapshot_source: str = "manual",
    ) -> dict[str, Any]:
        """Register or upsert one agent entry."""
        actor = actor or "anonymous"
        source_type = str(payload.get("source_type") or "external")
        visibility = str(payload.get("visibility") or self.default_visibility)
        team = payload.get("team")
        tags = [str(tag) for tag in payload.get("tags") or []]

        if visibility not in {"public", "private", "team"}:
            raise RegistryValidationError("visibility must be one of: public, private, team")
        if source_type not in {"local", "external"}:
            raise RegistryValidationError("source_type must be one of: local, external")

        card_data = payload.get("card")
        card_url = payload.get("card_url")

        if card_data is None:
            if not card_url:
                raise RegistryValidationError("Either `card` or `card_url` is required")
            card_data = await self._fetch_agent_card(card_url)

        card = AgentCard.model_validate(card_data)
        card_json = card.model_dump(by_alias=True, mode="json")

        agent_id = str(payload.get("agent_id") or self._derive_agent_id(card_json))
        existing = await self.storage.get_agent(agent_id)
        if existing is not None and not can_write_agent(existing, principal):
            raise RegistryPermissionError("Only the owner (or staff) can update this agent")

        resolved_card_url = card_url or card_json.get("url")
        rpc_url = payload.get("rpc_url") or self._derive_rpc_url(card_json.get("url"))
        stream_url = payload.get("stream_url") or self._derive_stream_url(card_json.get("url"))

        record = {
            "agent_id": agent_id,
            "name": card_json.get("name") or agent_id,
            "description": card_json.get("description") or "",
            "source_type": source_type,
            "card_url": resolved_card_url,
            "rpc_url": rpc_url,
            "stream_url": stream_url,
            "agent_card_json": card_json,
            "visibility": visibility,
            "team": str(team) if team else None,
            "tags": tags,
            "status": str(payload.get("status") or "active"),
            "enabled": bool(payload.get("enabled", True)),
            "created_by": existing.get("created_by") if existing else actor,
            "updated_by": actor,
        }

        saved = await self.storage.upsert_agent(record)
        await self.storage.save_snapshot(agent_id, card_json, snapshot_source)

        principals = [str(value) for value in payload.get("allowed_principals") or []]
        await self.storage.replace_access(agent_id, principals)

        await self._index_record(saved)
        return saved

    async def refresh_agent(
        self,
        agent_id: str,
        *,
        actor: str | None,
        principal: RegistryPrincipalContext,
    ) -> dict[str, Any]:
        """Re-fetch card from `card_url` and update stored metadata."""
        actor = actor or "anonymous"
        existing = await self._require_agent(agent_id)
        if not can_write_agent(existing, principal):
            raise RegistryPermissionError("Only the owner (or staff) can refresh this agent")

        card_url = existing.get("card_url")
        if not card_url:
            raise RegistryValidationError("Agent has no card_url to refresh from")

        card_data = await self._fetch_agent_card(str(card_url))
        card = AgentCard.model_validate(card_data)
        card_json = card.model_dump(by_alias=True, mode="json")

        updated = {
            **existing,
            "name": card_json.get("name") or existing.get("name") or agent_id,
            "description": card_json.get("description") or "",
            "agent_card_json": card_json,
            "updated_by": actor,
            "status": "active",
            "last_checked_at": datetime.now(UTC).isoformat(),
            "last_seen_ok_at": datetime.now(UTC).isoformat(),
        }

        saved = await self.storage.upsert_agent(updated)
        await self.storage.save_snapshot(agent_id, card_json, "refresh")
        await self._index_record(saved)
        return saved

    async def get_agent(
        self,
        agent_id: str,
        *,
        principal: RegistryPrincipalContext,
    ) -> dict[str, Any]:
        """Read one visible agent."""
        existing = await self._require_agent(agent_id)
        allowed = await self.storage.get_access(agent_id)
        if not can_read_agent(existing, principal, allowed):
            raise RegistryNotFoundError(f"Agent `{agent_id}` not found")
        return existing

    async def update_agent(
        self,
        agent_id: str,
        payload: dict[str, Any],
        *,
        actor: str | None,
        principal: RegistryPrincipalContext,
    ) -> dict[str, Any]:
        """Patch metadata fields for one agent."""
        actor = actor or "anonymous"
        existing = await self._require_agent(agent_id)
        if not can_write_agent(existing, principal):
            raise RegistryPermissionError("Only the owner (or staff) can update this agent")

        updates = dict(existing)

        mutable_fields = {
            "rpc_url",
            "stream_url",
            "visibility",
            "team",
            "tags",
            "enabled",
            "status",
            "card_url",
        }
        for field in mutable_fields:
            if field in payload:
                updates[field] = payload[field]

        if "card" in payload and payload["card"] is not None:
            card = AgentCard.model_validate(payload["card"])
            updates["agent_card_json"] = card.model_dump(by_alias=True, mode="json")
            updates["name"] = updates["agent_card_json"].get("name") or existing.get("name")
            updates["description"] = updates["agent_card_json"].get("description") or ""

        updates["updated_by"] = actor

        saved = await self.storage.upsert_agent(updates)
        if "agent_card_json" in updates:
            await self.storage.save_snapshot(agent_id, updates["agent_card_json"], "manual")

        if "allowed_principals" in payload:
            allowed_values = [str(value) for value in payload["allowed_principals"] or []]
            await self.storage.replace_access(agent_id, allowed_values)

        await self._index_record(saved)
        return saved

    async def delete_agent(
        self,
        agent_id: str,
        *,
        principal: RegistryPrincipalContext,
    ) -> bool:
        """Delete one agent if the caller is allowed."""
        existing = await self._require_agent(agent_id)
        if not can_write_agent(existing, principal):
            raise RegistryPermissionError("Only the owner (or staff) can delete this agent")

        deleted = await self.storage.delete_agent(agent_id)
        if self.vector_index is not None:
            await self.vector_index.delete(agent_id)
        return deleted

    async def list_agents(
        self,
        *,
        principal: RegistryPrincipalContext,
        query: str = "",
        skill: str | None = None,
        tag: str | None = None,
        visibility: str | None = None,
        source: str | None = None,
        semantic: bool = False,
        hybrid: bool = True,
        limit: int = 20,
        offset: int = 0,
    ) -> dict[str, Any]:
        """List and search visible agents."""
        records = await self.storage.list_agents()

        visible: list[dict[str, Any]] = []
        for record in records:
            allowed = await self.storage.get_access(str(record["agent_id"]))
            if not can_read_agent(record, principal, allowed):
                continue
            visible.append(record)

        filtered = [
            record
            for record in visible
            if self._match_filters(
                record,
                skill=skill,
                tag=tag,
                visibility=visibility,
                source=source,
            )
        ]

        lexical_scores: dict[str, float] = {}
        for record in filtered:
            lexical_scores[str(record["agent_id"])] = lexical_score(record, query)

        score_map = lexical_scores

        use_vector = semantic and self.vector_index is not None and self.embedding_backend is not None
        if use_vector:
            query_text = query.strip() or " ".join([skill or "", tag or ""]).strip()
            if query_text:
                query_embedding = await self.embedding_backend.embed_text(query_text)
                vector_hits = await self.vector_index.query(
                    query_embedding,
                    limit=max(limit + offset, 20),
                    filters={},
                )
                vector_scores = dict(vector_hits)
                if hybrid:
                    score_map = merge_scores(
                        lexical_scores,
                        vector_scores,
                        self.lexical_weight,
                        self.vector_weight,
                    )
                else:
                    score_map = vector_scores

        filtered.sort(
            key=lambda record: (
                -score_map.get(str(record["agent_id"]), 0.0),
                str(record.get("name") or "").lower(),
            )
        )

        total = len(filtered)
        paginated = filtered[offset : offset + limit]
        return {"count": total, "results": paginated}

    async def list_extensions(self, *, principal: RegistryPrincipalContext) -> dict[str, int]:
        """Aggregate extension URIs for visible agents."""
        records = await self.storage.list_agents()
        visible_agent_ids = set()
        for record in records:
            agent_id = str(record["agent_id"])
            allowed = await self.storage.get_access(agent_id)
            if can_read_agent(record, principal, allowed):
                visible_agent_ids.add(agent_id)
        if not visible_agent_ids:
            return {}

        # Re-count against visible subset to avoid leaking hidden extension usage.
        counts: dict[str, int] = {}
        for record in records:
            agent_id = str(record["agent_id"])
            if agent_id not in visible_agent_ids:
                continue
            card = record.get("agent_card_json") or {}
            for extension in card.get("extensions", []) or []:
                uri = extension.get("uri") if isinstance(extension, dict) else None
                if uri:
                    uri_value = str(uri)
                    counts[uri_value] = counts.get(uri_value, 0) + 1

        # keep deterministic ordering if converted to list by caller
        return dict(sorted(counts.items(), key=lambda item: item[0]))

    async def health_check_agent(
        self,
        agent_id: str,
        *,
        principal: RegistryPrincipalContext,
    ) -> dict[str, Any]:
        """Ping card URL and update health fields."""
        record = await self._require_agent(agent_id)
        if not can_write_agent(record, principal):
            raise RegistryPermissionError("Only the owner (or staff) can run health checks")

        card_url = record.get("card_url")
        if not card_url:
            raise RegistryValidationError("Agent has no card_url to check")

        ok = False
        try:
            await self._fetch_agent_card(str(card_url))
            ok = True
        except Exception:
            ok = False

        updated = {
            **record,
            "status": "active" if ok else "unreachable",
            "last_checked_at": datetime.now(UTC).isoformat(),
            "last_seen_ok_at": datetime.now(UTC).isoformat() if ok else record.get("last_seen_ok_at"),
        }
        return await self.storage.upsert_agent(updated)

    async def _require_agent(self, agent_id: str) -> dict[str, Any]:
        existing = await self.storage.get_agent(agent_id)
        if existing is None:
            raise RegistryNotFoundError(f"Agent `{agent_id}` not found")
        return existing

    async def _fetch_agent_card(self, card_url: str) -> dict[str, Any]:
        self._validate_remote_url(card_url)

        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            response = await client.get(card_url)
            response.raise_for_status()

            content_type = response.headers.get("content-type", "")
            if "json" not in content_type.lower():
                raise RegistryValidationError("Card URL must return JSON content")

            body = response.content
            if len(body) > self.max_card_bytes:
                raise RegistryValidationError(
                    f"Card payload exceeds max size ({self.max_card_bytes} bytes)"
                )

            try:
                payload = json.loads(body.decode("utf-8"))
            except json.JSONDecodeError as exc:
                raise RegistryValidationError(f"Card payload is not valid JSON: {exc}") from exc

        if not isinstance(payload, dict):
            raise RegistryValidationError("Card payload must be a JSON object")

        return payload

    def _validate_remote_url(self, url: str) -> None:
        parsed = urlparse(url)
        if not parsed.scheme:
            raise RegistryValidationError("URL must include a scheme")

        if parsed.scheme not in self.allowed_schemes:
            localhost = {"localhost", "127.0.0.1", "::1"}
            if not (
                self.allow_insecure_localhost
                and parsed.scheme in {"http", "https"}
                and (parsed.hostname or "") in localhost
            ):
                supported = ", ".join(sorted(self.allowed_schemes))
                raise RegistryValidationError(f"URL scheme must be one of: {supported}")

    @staticmethod
    def _derive_agent_id(card_json: dict[str, Any]) -> str:
        raw = str(card_json.get("name") or card_json.get("url") or "")
        slug = slugify(raw)
        return slug or f"agent-{uuid4().hex[:12]}"

    @staticmethod
    def _derive_rpc_url(base_url: str | None) -> str | None:
        if not base_url:
            return None
        return base_url.rstrip("/") + "/rpc/"

    @staticmethod
    def _derive_stream_url(base_url: str | None) -> str | None:
        if not base_url:
            return None
        return base_url.rstrip("/") + "/{task_id}/stream/"

    @staticmethod
    def _match_filters(
        record: dict[str, Any],
        *,
        skill: str | None,
        tag: str | None,
        visibility: str | None,
        source: str | None,
    ) -> bool:
        if visibility and record.get("visibility") != visibility:
            return False

        if source and record.get("source_type") != source:
            return False

        if tag:
            tag_l = tag.lower()
            tags = [str(value).lower() for value in record.get("tags") or []]
            if tag_l not in tags:
                return False

        if skill:
            card = record.get("agent_card_json") or {}
            skill_l = skill.lower()
            found = False
            for item in card.get("skills") or []:
                if not isinstance(item, dict):
                    continue
                if skill_l in str(item.get("id") or "").lower() or skill_l in str(
                    item.get("name") or ""
                ).lower():
                    found = True
                    break
            if not found:
                return False

        return True

    async def _index_record(self, record: dict[str, Any]) -> None:
        if self.vector_index is None or self.embedding_backend is None:
            return

        text = self._build_embedding_text(record)
        if not text.strip():
            return

        embedding = await self.embedding_backend.embed_text(text)
        metadata = {
            "visibility": record.get("visibility"),
            "source_type": record.get("source_type"),
        }
        await self.vector_index.upsert(str(record["agent_id"]), embedding, metadata)

    @staticmethod
    def _build_embedding_text(record: dict[str, Any]) -> str:
        card = record.get("agent_card_json") or {}
        parts: list[str] = []
        parts.append(str(record.get("name") or ""))
        parts.append(str(record.get("description") or ""))

        for tag in record.get("tags") or []:
            parts.append(str(tag))

        for skill in card.get("skills") or []:
            if not isinstance(skill, dict):
                continue
            parts.append(str(skill.get("id") or ""))
            parts.append(str(skill.get("name") or ""))
            parts.append(str(skill.get("description") or ""))
            for tag in skill.get("tags") or []:
                parts.append(str(tag))

        return "\n".join([part for part in parts if part]).strip()
