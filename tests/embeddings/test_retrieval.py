from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from clipping_juridico.embeddings.models import ChunkPayload, EmbeddingMetadata
from clipping_juridico.embeddings.provider import EmbeddingProvider
from clipping_juridico.embeddings.repository import EmbeddingsRepository
from clipping_juridico.embeddings.retrieval import HybridRetriever, combine_scores


class FakeProvider(EmbeddingProvider):
    model_name = "fake"
    dimension = 3

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0, 0.0] for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        if "bancario" in text.lower():
            return [1.0, 0.0, 0.0]
        return [0.0, 1.0, 0.0]


def _seed(repo: EmbeddingsRepository) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with repo.connect() as conn:
        conn.execute(
            """
            INSERT INTO article (id, title, summary, source, original_url, section_id, published_at, content_hash, extraction_status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "a1",
                "Noticia do setor bancario",
                "Resumo acordo",
                "fonte-1",
                "https://exemplo/1",
                "bancario",
                "2026-08-20T08:00:00+00:00",
                "hash-a1",
                "ok",
                now,
                now,
            ),
        )
        conn.execute(
            """
            INSERT INTO content (article_id, clean_text, word_count, content_hash, extraction_status, extracted_at, http_status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "a1",
                "acordo coletivo bancario",
                3,
                "hash-a1",
                "ok",
                now,
                200,
            ),
        )
    repo.rebuild_article_fts()
    repo.save_chunks_and_embeddings(
        article_id="a1",
        chunks=[ChunkPayload(chunk_order=0, text="acordo coletivo bancario", text_hash="th1", token_count=3)],
        vectors=[[1.0, 0.0, 0.0]],
        embedding_meta=EmbeddingMetadata(
            model_name="intfloat/multilingual-e5-small",
            model_version="latest",
            dimension=3,
            generated_at=datetime.now(timezone.utc),
        ),
    )


def test_combine_scores_weighted() -> None:
    assert combine_scores(1.0, 0.0, semantic_weight=0.7) == 0.7


def test_hybrid_retriever_returns_hit(tmp_path: Path) -> None:
    repo = EmbeddingsRepository(tmp_path / "test.db")
    repo.init_schema()
    _seed(repo)

    retriever = HybridRetriever(
        repository=repo,
        provider=FakeProvider(),
        model_name="intfloat/multilingual-e5-small",
        model_version="latest",
    )
    hits = retriever.search(query="bancario", top_k=5)

    assert len(hits) >= 1
    assert hits[0].article_id == "a1"
    assert hits[0].semantic_score > 0.0