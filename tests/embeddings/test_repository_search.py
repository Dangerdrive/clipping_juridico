from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from clipping_juridico.embeddings.models import ChunkPayload, EmbeddingMetadata
from clipping_juridico.embeddings.repository import EmbeddingsRepository


def _seed_repository(repo: EmbeddingsRepository) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with repo.connect() as conn:
        conn.execute(
            """
            INSERT INTO article (id, title, summary, source, original_url, section_id, published_at, content_hash, extraction_status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "a1",
                "Negociacao coletiva bancarios",
                "Sindicato e acordo coletivo",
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
                "Texto sobre acordo coletivo de trabalho no setor bancario",
                10,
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


def test_lexical_search_returns_seeded_article(tmp_path: Path) -> None:
    repo = EmbeddingsRepository(tmp_path / "test.db")
    repo.init_schema()
    _seed_repository(repo)

    results = repo.lexical_search(query="acordo", limit=5)
    assert len(results) == 1
    assert results[0].article_id == "a1"


def test_semantic_candidates_respect_model_and_filters(tmp_path: Path) -> None:
    repo = EmbeddingsRepository(tmp_path / "test.db")
    repo.init_schema()
    _seed_repository(repo)

    results = repo.semantic_candidates(
        model_name="intfloat/multilingual-e5-small",
        model_version="latest",
        limit=10,
        section_id="bancario",
        date_from="2026-08-01T00:00:00+00:00",
        date_to="2026-08-31T23:59:59+00:00",
    )

    assert len(results) == 1
    assert results[0].article_id == "a1"
    assert results[0].vector == [1.0, 0.0, 0.0]


def test_failed_articles_returns_only_blocked_or_error(tmp_path: Path) -> None:
    repo = EmbeddingsRepository(tmp_path / "test.db")
    repo.init_schema()
    now = datetime.now(timezone.utc).isoformat()

    with repo.connect() as conn:
        conn.execute(
            """
            INSERT INTO article (id, title, summary, source, original_url, section_id, published_at, content_hash, extraction_status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "a1",
                "Artigo ok",
                "resumo",
                "fonte",
                "https://exemplo/1",
                None,
                "2026-08-20T08:00:00+00:00",
                "hash-ok",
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
            ("a1", "texto ok", 2, "hash-ok", "ok", now, 200),
        )
        conn.execute(
            """
            INSERT INTO article (id, title, summary, source, original_url, section_id, published_at, content_hash, extraction_status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "a2",
                "Artigo bloqueado",
                "resumo",
                "fonte",
                "https://exemplo/2",
                None,
                "2026-08-20T09:00:00+00:00",
                "hash-blocked",
                "blocked",
                now,
                now,
            ),
        )
        conn.execute(
            """
            INSERT INTO content (article_id, clean_text, word_count, content_hash, extraction_status, extracted_at, http_status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ("a2", "texto", 1, "hash-blocked", "blocked", now, 403),
        )

    failed = repo.failed_articles(limit=10)
    assert [article.article_id for article in failed] == ["a2"]
    assert failed[0].original_url == "https://exemplo/2"


def test_log_extraction_attempt_increments_number(tmp_path: Path) -> None:
    repo = EmbeddingsRepository(tmp_path / "test.db")
    repo.init_schema()
    now = datetime.now(timezone.utc).isoformat()

    with repo.connect() as conn:
        conn.execute(
            """
            INSERT INTO article (id, title, summary, source, original_url, section_id, published_at, content_hash, extraction_status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "a1",
                "Artigo",
                "resumo",
                "fonte",
                "https://exemplo/1",
                None,
                "2026-08-20T08:00:00+00:00",
                "hash",
                "blocked",
                now,
                now,
            ),
        )
        conn.execute(
            """
            INSERT INTO content (article_id, clean_text, word_count, content_hash, extraction_status, extracted_at, http_status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ("a1", "texto", 1, "hash", "blocked", now, 403),
        )

    first = repo.next_attempt_number("a1")
    assert first == 1

    repo.log_extraction_attempt("a1", first, "blocked", 403, error_message="forbidden")
    second = repo.next_attempt_number("a1")
    assert second == 2

    repo.log_extraction_attempt("a1", second, "ok", 200)
    with repo.connect() as conn:
        rows = conn.execute(
            "SELECT attempt_number, extraction_status FROM extraction_attempt WHERE article_id = ? ORDER BY attempt_number",
            ("a1",),
        ).fetchall()
    assert [(row["attempt_number"], row["extraction_status"]) for row in rows] == [(1, "blocked"), (2, "ok")]


def test_backup_to_produces_restorable_copy(tmp_path: Path) -> None:
    repo = EmbeddingsRepository(tmp_path / "source.db")
    repo.init_schema()
    _seed_repository(repo)

    backup_path = tmp_path / "backups" / "backup.db"
    repo.backup_to(backup_path)
    assert backup_path.exists()

    restored = EmbeddingsRepository(backup_path)
    with restored.connect() as conn:
        row = conn.execute("SELECT COUNT(*) AS total FROM article").fetchone()
    assert row["total"] == 1

    restored_results = restored.lexical_search(query="acordo", limit=5)
    assert len(restored_results) == 1
    assert restored_results[0].article_id == "a1"
