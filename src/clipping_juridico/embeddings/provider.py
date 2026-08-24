from __future__ import annotations

from typing import Protocol, Sequence


class EmbeddingProvider(Protocol):
    model_name: str
    dimension: int

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Generate embeddings for document-like passages."""

    def embed_query(self, text: str) -> list[float]:
        """Generate embedding for a user query."""
