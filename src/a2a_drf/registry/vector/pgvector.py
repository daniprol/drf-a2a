"""PostgreSQL pgvector-backed index backend."""

from __future__ import annotations

import json
from typing import Any

from asgiref.sync import sync_to_async
from django.db import connection

from a2a_drf.registry.vector.base import VectorIndexBackend


class PgVectorIndex(VectorIndexBackend):
    """pgvector index backend using raw SQL for portability inside this package."""

    def __init__(self, dimension: int = 3072, table_name: str = "a2a_drf_registry_vectors"):
        self.dimension = int(dimension)
        self.table_name = table_name

    def _ensure_table(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute("CREATE EXTENSION IF NOT EXISTS vector")
            cursor.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {self.table_name} (
                    agent_id TEXT PRIMARY KEY,
                    embedding vector({self.dimension}) NOT NULL,
                    metadata JSONB NOT NULL DEFAULT '{{}}'::jsonb,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            cursor.execute(
                f"CREATE INDEX IF NOT EXISTS {self.table_name}_embedding_idx "
                f"ON {self.table_name} USING ivfflat (embedding vector_cosine_ops)"
            )

    @sync_to_async
    def upsert(self, agent_id: str, embedding: list[float], metadata: dict[str, Any]) -> None:
        self._ensure_table()
        literal = "[" + ",".join(str(value) for value in embedding) + "]"
        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                INSERT INTO {self.table_name} (agent_id, embedding, metadata)
                VALUES (%s, %s::vector, %s::jsonb)
                ON CONFLICT (agent_id)
                DO UPDATE SET
                    embedding = EXCLUDED.embedding,
                    metadata = EXCLUDED.metadata,
                    updated_at = NOW()
                """,
                [agent_id, literal, json.dumps(metadata)],
            )

    @sync_to_async
    def delete(self, agent_id: str) -> None:
        self._ensure_table()
        with connection.cursor() as cursor:
            cursor.execute(f"DELETE FROM {self.table_name} WHERE agent_id = %s", [agent_id])

    @sync_to_async
    def query(
        self,
        embedding: list[float],
        limit: int = 20,
        filters: dict[str, Any] | None = None,
    ) -> list[tuple[str, float]]:
        self._ensure_table()
        filters = filters or {}
        literal = "[" + ",".join(str(value) for value in embedding) + "]"

        where_clauses: list[str] = []
        where_params: list[Any] = []

        if "visibility" in filters:
            where_clauses.append("metadata->>'visibility' = %s")
            where_params.append(str(filters["visibility"]))

        where_sql = ""
        if where_clauses:
            where_sql = "WHERE " + " AND ".join(where_clauses)

        params = [literal, *where_params, literal, limit]
        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT agent_id, 1 - (embedding <=> %s::vector) AS score
                FROM {self.table_name}
                {where_sql}
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                params,
            )
            rows = cursor.fetchall()
        return [(str(agent_id), float(score)) for agent_id, score in rows]

    @sync_to_async
    def stats(self) -> dict[str, Any]:
        self._ensure_table()
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT COUNT(*) FROM {self.table_name}")
            count = int(cursor.fetchone()[0])
        return {
            "backend": "pgvector",
            "count": count,
            "dimension": self.dimension,
        }
