"""Azure OpenAI embeddings backend."""

from __future__ import annotations

import httpx

from a2a_drf.registry.embeddings.base import EmbeddingBackend


class AzureOpenAIEmbeddingBackend(EmbeddingBackend):
    """Use Azure OpenAI embedding deployments for semantic search."""

    def __init__(
        self,
        api_key: str,
        endpoint: str,
        deployment: str,
        api_version: str = "2024-10-21",
        model: str = "text-embeddings-3-large",
        timeout_seconds: float = 20.0,
    ):
        self.api_key = api_key
        self.endpoint = endpoint.rstrip("/")
        self.deployment = deployment
        self.api_version = api_version
        self.model = model
        self.timeout_seconds = timeout_seconds

    async def embed_text(self, text: str) -> list[float]:
        url = (
            f"{self.endpoint}/openai/deployments/{self.deployment}/embeddings"
            f"?api-version={self.api_version}"
        )
        headers = {
            "api-key": self.api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "input": text,
            "model": self.model,
        }

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()

        embeddings = data.get("data") or []
        if not embeddings:
            raise ValueError("Azure embeddings response did not include vector data")

        vector = embeddings[0].get("embedding")
        if not isinstance(vector, list):
            raise ValueError("Azure embeddings response embedding is invalid")

        return [float(value) for value in vector]
