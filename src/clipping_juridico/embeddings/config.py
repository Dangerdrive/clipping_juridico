from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class ChunkingConfig:
    chunk_size_tokens: int = 600
    overlap_tokens: int = 80
    min_chunk_tokens: int = 60


@dataclass(slots=True)
class EmbeddingConfig:
    model_name: str = "intfloat/multilingual-e5-small"
    model_version: str = "latest"
    batch_size: int = 16
    normalize_vectors: bool = True


@dataclass(slots=True)
class IndexingConfig:
    sqlite_path: Path = Path("data/sqlite/clipping.db")
    max_articles_per_run: int = 500
    preprocessor_version: str = "v1"
    chunking_version: str = "v1"
    only_successful_extractions: bool = True
