from __future__ import annotations

from dataclasses import dataclass
from math import sqrt

from clipping_juridico.embeddings.provider import EmbeddingProvider
from clipping_juridico.embeddings.repository import EmbeddingsRepository


def combine_scores(semantic_score: float, lexical_score: float, semantic_weight: float = 0.7) -> float:
    lexical_weight = 1.0 - semantic_weight
    return semantic_weight * semantic_score + lexical_weight * lexical_score


@dataclass(slots=True)
class RetrievalHit:
    article_id: str
    chunk_id: str | None
    title: str | None
    source: str | None
    section_id: str | None
    published_at: str | None
    chunk_text: str | None
    semantic_score: float
    lexical_score: float
    final_score: float


class HybridRetriever:
    def __init__(
        self,
        repository: EmbeddingsRepository,
        provider: EmbeddingProvider,
        model_name: str,
        model_version: str,
    ) -> None:
        self.repository = repository
        self.provider = provider
        self.model_name = model_name
        self.model_version = model_version

    @staticmethod
    def _cosine_similarity(a: list[float], b: list[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b, strict=True))
        norm_a = sqrt(sum(x * x for x in a))
        norm_b = sqrt(sum(y * y for y in b))
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        return dot / (norm_a * norm_b)

    @staticmethod
    def _normalize_lexical_rank(rank: float) -> float:
        # FTS5 bm25 returns lower-is-better scores; convert to higher-is-better in (0, 1].
        return 1.0 / (1.0 + max(rank, 0.0))

    def search(
        self,
        query: str,
        top_k: int = 20,
        semantic_weight: float = 0.7,
        section_id: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        max_chunks_per_article: int = 2,
        semantic_candidate_limit: int = 600,
    ) -> list[RetrievalHit]:
        query_vector = self.provider.embed_query(query)
        lexical_candidates = self.repository.lexical_search(
            query=query,
            limit=max(top_k * 3, 30),
            section_id=section_id,
            date_from=date_from,
            date_to=date_to,
        )
        semantic_candidates = self.repository.semantic_candidates(
            model_name=self.model_name,
            model_version=self.model_version,
            limit=semantic_candidate_limit,
            section_id=section_id,
            date_from=date_from,
            date_to=date_to,
        )

        lexical_scores: dict[str, float] = {}
        lexical_meta: dict[str, tuple[str, str | None, str | None, str | None]] = {}
        for item in lexical_candidates:
            lexical_scores[item.article_id] = self._normalize_lexical_rank(item.rank)
            lexical_meta[item.article_id] = (
                item.title,
                item.source,
                item.section_id,
                item.published_at,
            )

        semantic_hits_by_article: dict[
            str,
            list[tuple[float, str, str, str | None, str | None, str | None, str | None]],
        ] = {}
        for item in semantic_candidates:
            semantic_score = self._cosine_similarity(query_vector, item.vector)
            semantic_hits_by_article.setdefault(item.article_id, []).append(
                (
                    semantic_score,
                    item.chunk_id,
                    item.title,
                    item.chunk_text,
                    item.source,
                    item.section_id,
                    item.published_at,
                )
            )

        all_article_ids = set(lexical_scores.keys()) | set(semantic_hits_by_article.keys())
        merged: list[RetrievalHit] = []

        for article_id in all_article_ids:
            semantic_hits = sorted(semantic_hits_by_article.get(article_id, []), key=lambda x: x[0], reverse=True)
            semantic_hits = semantic_hits[:max_chunks_per_article] or [(0.0, "", "", None, None, None, None)]

            for semantic_score, chunk_id, semantic_title, chunk_text, source, section, published_at in semantic_hits:
                lexical_score = lexical_scores.get(article_id, 0.0)

                title = semantic_title or None
                if article_id in lexical_meta:
                    title = lexical_meta[article_id][0]
                    source = source or lexical_meta[article_id][1]
                    section = section or lexical_meta[article_id][2]
                    published_at = published_at or lexical_meta[article_id][3]

                final_score = combine_scores(semantic_score=semantic_score, lexical_score=lexical_score, semantic_weight=semantic_weight)
                merged.append(
                    RetrievalHit(
                        article_id=article_id,
                        chunk_id=chunk_id or None,
                        title=title,
                        source=source,
                        section_id=section,
                        published_at=published_at,
                        chunk_text=chunk_text,
                        semantic_score=semantic_score,
                        lexical_score=lexical_score,
                        final_score=final_score,
                    )
                )

        merged.sort(key=lambda hit: hit.final_score, reverse=True)
        return merged[:top_k]
