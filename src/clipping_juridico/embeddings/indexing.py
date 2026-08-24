from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timezone

from clipping_juridico.embeddings.chunking import ParagraphChunker
from clipping_juridico.embeddings.config import ChunkingConfig, EmbeddingConfig, IndexingConfig
from clipping_juridico.embeddings.models import ChunkPayload, EmbeddingMetadata
from clipping_juridico.embeddings.preprocessing import normalize_text, sha256_text
from clipping_juridico.embeddings.provider import EmbeddingProvider
from clipping_juridico.embeddings.repository import EmbeddingsRepository


@dataclass(slots=True)
class IndexingReport:
    scanned_articles: int = 0
    indexed_articles: int = 0
    skipped_articles: int = 0
    generated_chunks: int = 0
    elapsed_seconds: float = 0.0
    articles_per_minute: float = 0.0
    chunks_per_minute: float = 0.0


def compute_throughput(
    indexed_articles: int,
    generated_chunks: int,
    elapsed_seconds: float,
) -> tuple[float, float]:
    if elapsed_seconds <= 0:
        return 0.0, 0.0
    minutes = elapsed_seconds / 60.0
    return indexed_articles / minutes, generated_chunks / minutes


class IndexingService:
    def __init__(
        self,
        repository: EmbeddingsRepository,
        provider: EmbeddingProvider,
        indexing_cfg: IndexingConfig,
        embedding_cfg: EmbeddingConfig,
        chunking_cfg: ChunkingConfig,
    ) -> None:
        self.repository = repository
        self.provider = provider
        self.indexing_cfg = indexing_cfg
        self.embedding_cfg = embedding_cfg
        self.chunker = ParagraphChunker(
            chunk_size_tokens=chunking_cfg.chunk_size_tokens,
            overlap_tokens=chunking_cfg.overlap_tokens,
        )

    def run(self) -> IndexingReport:
        started = time.perf_counter()
        report = IndexingReport()

        articles = self.repository.pending_articles(
            limit=self.indexing_cfg.max_articles_per_run,
            only_successful_extractions=self.indexing_cfg.only_successful_extractions,
        )

        for article in articles:
            report.scanned_articles += 1

            if not self.repository.needs_reindex(
                article_id=article.article_id,
                content_hash=article.content_hash,
                model_name=self.embedding_cfg.model_name,
                model_version=self.embedding_cfg.model_version,
                chunking_version=self.indexing_cfg.chunking_version,
                preprocessor_version=self.indexing_cfg.preprocessor_version,
            ):
                report.skipped_articles += 1
                continue

            normalized = normalize_text(article.clean_text or "")
            if not normalized:
                report.skipped_articles += 1
                continue

            chunks = self.chunker.split(normalized)
            if not chunks:
                report.skipped_articles += 1
                continue

            payloads = [
                ChunkPayload(
                    chunk_order=chunk.order,
                    text=chunk.text,
                    text_hash=sha256_text(chunk.text),
                    token_count=chunk.token_count,
                )
                for chunk in chunks
            ]

            vectors = self.provider.embed_documents([p.text for p in payloads])

            self.repository.save_chunks_and_embeddings(
                article_id=article.article_id,
                chunks=payloads,
                vectors=vectors,
                embedding_meta=EmbeddingMetadata(
                    model_name=self.embedding_cfg.model_name,
                    model_version=self.embedding_cfg.model_version,
                    dimension=self.provider.dimension,
                    generated_at=datetime.now(timezone.utc),
                ),
            )

            self.repository.mark_indexed(
                article_id=article.article_id,
                content_hash=article.content_hash,
                model_name=self.embedding_cfg.model_name,
                model_version=self.embedding_cfg.model_version,
                chunking_version=self.indexing_cfg.chunking_version,
                preprocessor_version=self.indexing_cfg.preprocessor_version,
            )

            report.indexed_articles += 1
            report.generated_chunks += len(payloads)

        report.elapsed_seconds = time.perf_counter() - started
        report.articles_per_minute, report.chunks_per_minute = compute_throughput(
            report.indexed_articles,
            report.generated_chunks,
            report.elapsed_seconds,
        )

        self.repository.rebuild_article_fts()
        return report
