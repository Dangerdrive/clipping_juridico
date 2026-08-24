from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(slots=True)
class ArticleForIndexing:
    article_id: str
    title: str
    summary: str | None
    source: str | None
    section_id: str | None
    published_at: str | None
    clean_text: str | None
    content_hash: str
    extraction_status: str
    original_url: str | None = None


@dataclass(slots=True)
class ChunkPayload:
    chunk_order: int
    text: str
    text_hash: str
    token_count: int


@dataclass(slots=True)
class EmbeddingMetadata:
    model_name: str
    model_version: str
    dimension: int
    generated_at: datetime


@dataclass(slots=True)
class LexicalCandidate:
    article_id: str
    title: str
    source: str | None
    section_id: str | None
    published_at: str | None
    rank: float


@dataclass(slots=True)
class SemanticCandidate:
    article_id: str
    chunk_id: str
    title: str
    chunk_text: str
    source: str | None
    section_id: str | None
    published_at: str | None
    vector: list[float]


@dataclass(slots=True)
class IngestionRecord:
    article_id: str
    title: str
    summary: str | None
    source: str | None
    original_url: str | None
    section_id: str | None
    published_at: str | None
    clean_text: str | None
    content_hash: str
    extraction_status: str
    http_status: int | None = None
