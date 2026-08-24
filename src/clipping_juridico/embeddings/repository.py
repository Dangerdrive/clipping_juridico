from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from clipping_juridico.embeddings.models import (
    ArticleForIndexing,
    ChunkPayload,
    EmbeddingMetadata,
    IngestionRecord,
    LexicalCandidate,
    SemanticCandidate,
)


class EmbeddingsRepository:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self) -> Iterable[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init_schema(self) -> None:
        schema_path = Path(__file__).resolve().parents[1] / "db" / "schema.sql"
        with self.connect() as conn:
            conn.executescript(schema_path.read_text(encoding="utf-8"))

    def backup_to(self, target_path: Path) -> Path:
        target_path.parent.mkdir(parents=True, exist_ok=True)
        src = sqlite3.connect(self.db_path)
        dest = sqlite3.connect(target_path)
        try:
            with dest:
                src.backup(dest)
        finally:
            dest.close()
            src.close()
        return target_path

    def pending_articles(self, limit: int = 500, only_successful_extractions: bool = True) -> list[ArticleForIndexing]:
        conditions = ["c.clean_text IS NOT NULL", "c.clean_text != ''"]
        if only_successful_extractions:
            conditions.append("c.extraction_status = 'ok'")

        where_clause = " AND ".join(conditions)
        sql = f"""
        SELECT
            a.id AS article_id,
            a.title,
            a.summary,
            a.source,
            a.section_id,
            a.published_at,
            a.original_url,
            c.clean_text,
            c.content_hash,
            c.extraction_status
        FROM article a
        JOIN content c ON c.article_id = a.id
        WHERE {where_clause}
        ORDER BY a.published_at DESC, a.updated_at DESC
        LIMIT ?
        """

        with self.connect() as conn:
            rows = conn.execute(sql, (limit,)).fetchall()

        return [
            ArticleForIndexing(
                article_id=row["article_id"],
                title=row["title"],
                summary=row["summary"],
                source=row["source"],
                section_id=row["section_id"],
                published_at=row["published_at"],
                clean_text=row["clean_text"],
                content_hash=row["content_hash"],
                extraction_status=row["extraction_status"],
                original_url=row["original_url"],
            )
            for row in rows
        ]

    def failed_articles(self, limit: int = 100) -> list[ArticleForIndexing]:
        sql = """
        SELECT
            a.id AS article_id,
            a.title,
            a.summary,
            a.source,
            a.section_id,
            a.published_at,
            a.original_url,
            c.clean_text,
            c.content_hash,
            c.extraction_status
        FROM article a
        JOIN content c ON c.article_id = a.id
        WHERE c.extraction_status IN ('blocked', 'error')
        ORDER BY a.updated_at DESC
        LIMIT ?
        """
        with self.connect() as conn:
            rows = conn.execute(sql, (limit,)).fetchall()

        return [
            ArticleForIndexing(
                article_id=row["article_id"],
                title=row["title"],
                summary=row["summary"],
                source=row["source"],
                section_id=row["section_id"],
                published_at=row["published_at"],
                clean_text=row["clean_text"],
                content_hash=row["content_hash"],
                extraction_status=row["extraction_status"],
                original_url=row["original_url"],
            )
            for row in rows
        ]

    def next_attempt_number(self, article_id: str) -> int:
        sql = """
        SELECT COALESCE(MAX(attempt_number), 0) + 1 AS next_number
        FROM extraction_attempt
        WHERE article_id = ?
        """
        with self.connect() as conn:
            row = conn.execute(sql, (article_id,)).fetchone()
        return int(row["next_number"])

    def log_extraction_attempt(
        self,
        article_id: str,
        attempt_number: int,
        extraction_status: str,
        http_status: int | None,
        error_message: str | None = None,
    ) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO extraction_attempt (
                    id,
                    article_id,
                    attempt_number,
                    extraction_status,
                    http_status,
                    attempted_at,
                    error_message
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    article_id,
                    attempt_number,
                    extraction_status,
                    http_status,
                    now_iso,
                    error_message,
                ),
            )

    def needs_reindex(
        self,
        article_id: str,
        content_hash: str,
        model_name: str,
        model_version: str,
        chunking_version: str,
        preprocessor_version: str,
    ) -> bool:
        sql = """
        SELECT indexed_content_hash
        FROM embedding_index_state
        WHERE article_id = ?
          AND model_name = ?
          AND model_version = ?
          AND chunking_version = ?
          AND preprocessor_version = ?
        """
        with self.connect() as conn:
            row = conn.execute(
                sql,
                (article_id, model_name, model_version, chunking_version, preprocessor_version),
            ).fetchone()
        return row is None or row["indexed_content_hash"] != content_hash

    def save_chunks_and_embeddings(
        self,
        article_id: str,
        chunks: list[ChunkPayload],
        vectors: list[list[float]],
        embedding_meta: EmbeddingMetadata,
    ) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        if len(chunks) != len(vectors):
            raise ValueError("chunks and vectors length mismatch")

        with self.connect() as conn:
            conn.execute("DELETE FROM embedding WHERE chunk_id IN (SELECT id FROM article_chunk WHERE article_id = ?)", (article_id,))
            conn.execute("DELETE FROM article_chunk WHERE article_id = ?", (article_id,))

            for chunk, vector in zip(chunks, vectors, strict=True):
                chunk_id = str(uuid.uuid4())
                conn.execute(
                    """
                    INSERT INTO article_chunk (id, article_id, chunk_order, text, text_hash, token_count, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        chunk_id,
                        article_id,
                        chunk.chunk_order,
                        chunk.text,
                        chunk.text_hash,
                        chunk.token_count,
                        now_iso,
                    ),
                )

                conn.execute(
                    """
                    INSERT INTO embedding (id, chunk_id, model_name, model_version, dimension, vector_json, generated_at, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        chunk_id,
                        embedding_meta.model_name,
                        embedding_meta.model_version,
                        embedding_meta.dimension,
                        json.dumps(vector, ensure_ascii=False),
                        embedding_meta.generated_at.isoformat(),
                        "ok",
                    ),
                )

    def mark_indexed(
        self,
        article_id: str,
        content_hash: str,
        model_name: str,
        model_version: str,
        chunking_version: str,
        preprocessor_version: str,
    ) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO embedding_index_state (
                    article_id,
                    indexed_content_hash,
                    model_name,
                    model_version,
                    chunking_version,
                    preprocessor_version,
                    indexed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(article_id) DO UPDATE SET
                    indexed_content_hash = excluded.indexed_content_hash,
                    model_name = excluded.model_name,
                    model_version = excluded.model_version,
                    chunking_version = excluded.chunking_version,
                    preprocessor_version = excluded.preprocessor_version,
                    indexed_at = excluded.indexed_at
                """,
                (
                    article_id,
                    content_hash,
                    model_name,
                    model_version,
                    chunking_version,
                    preprocessor_version,
                    now_iso,
                ),
            )

    def rebuild_article_fts(self) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM article_fts")
            conn.execute(
                """
                INSERT INTO article_fts(article_id, title, summary, clean_text)
                SELECT a.id, a.title, a.summary, c.clean_text
                FROM article a
                LEFT JOIN content c ON c.article_id = a.id
                """
            )

    def upsert_records(self, records: list[IngestionRecord]) -> int:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.connect() as conn:
            for record in records:
                conn.execute(
                    """
                    INSERT INTO article (
                        id,
                        title,
                        summary,
                        source,
                        original_url,
                        section_id,
                        published_at,
                        content_hash,
                        extraction_status,
                        created_at,
                        updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        title = excluded.title,
                        summary = excluded.summary,
                        source = excluded.source,
                        original_url = excluded.original_url,
                        section_id = excluded.section_id,
                        published_at = excluded.published_at,
                        content_hash = excluded.content_hash,
                        extraction_status = excluded.extraction_status,
                        updated_at = excluded.updated_at
                    """,
                    (
                        record.article_id,
                        record.title,
                        record.summary,
                        record.source,
                        record.original_url,
                        record.section_id,
                        record.published_at,
                        record.content_hash,
                        record.extraction_status,
                        now_iso,
                        now_iso,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO content (
                        article_id,
                        clean_text,
                        word_count,
                        content_hash,
                        extraction_status,
                        extracted_at,
                        http_status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(article_id) DO UPDATE SET
                        clean_text = excluded.clean_text,
                        word_count = excluded.word_count,
                        content_hash = excluded.content_hash,
                        extraction_status = excluded.extraction_status,
                        extracted_at = excluded.extracted_at,
                        http_status = excluded.http_status
                    """,
                    (
                        record.article_id,
                        record.clean_text,
                        len(record.clean_text.split()) if record.clean_text else 0,
                        record.content_hash,
                        record.extraction_status,
                        now_iso,
                        record.http_status,
                    ),
                )
        self.rebuild_article_fts()
        return len(records)

    def lexical_search(
        self,
        query: str,
        limit: int = 40,
        section_id: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[LexicalCandidate]:
        conditions = ["article_fts MATCH ?"]
        params: list[str | int] = [query]

        if section_id:
            conditions.append("a.section_id = ?")
            params.append(section_id)
        if date_from:
            conditions.append("a.published_at >= ?")
            params.append(date_from)
        if date_to:
            conditions.append("a.published_at <= ?")
            params.append(date_to)

        where_clause = " AND ".join(conditions)
        sql = f"""
        SELECT
            a.id AS article_id,
            a.title,
            a.source,
            a.section_id,
            a.published_at,
            bm25(article_fts) AS rank
        FROM article_fts
        JOIN article a ON a.id = article_fts.article_id
        WHERE {where_clause}
        ORDER BY rank ASC
        LIMIT ?
        """
        params.append(limit)

        with self.connect() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()

        return [
            LexicalCandidate(
                article_id=row["article_id"],
                title=row["title"],
                source=row["source"],
                section_id=row["section_id"],
                published_at=row["published_at"],
                rank=float(row["rank"]),
            )
            for row in rows
        ]

    def semantic_candidates(
        self,
        model_name: str,
        model_version: str,
        limit: int = 500,
        section_id: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[SemanticCandidate]:
        conditions = ["e.model_name = ?", "e.model_version = ?", "e.status = 'ok'"]
        params: list[str | int] = [model_name, model_version]

        if section_id:
            conditions.append("a.section_id = ?")
            params.append(section_id)
        if date_from:
            conditions.append("a.published_at >= ?")
            params.append(date_from)
        if date_to:
            conditions.append("a.published_at <= ?")
            params.append(date_to)

        where_clause = " AND ".join(conditions)
        sql = f"""
        SELECT
            a.id AS article_id,
            a.title,
            a.source,
            a.section_id,
            a.published_at,
            c.id AS chunk_id,
            c.text AS chunk_text,
            e.vector_json
        FROM embedding e
        JOIN article_chunk c ON c.id = e.chunk_id
        JOIN article a ON a.id = c.article_id
        WHERE {where_clause}
        ORDER BY a.published_at DESC, c.chunk_order ASC
        LIMIT ?
        """
        params.append(limit)

        with self.connect() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()

        candidates: list[SemanticCandidate] = []
        for row in rows:
            vector = json.loads(row["vector_json"])
            candidates.append(
                SemanticCandidate(
                    article_id=row["article_id"],
                    chunk_id=row["chunk_id"],
                    title=row["title"],
                    chunk_text=row["chunk_text"],
                    source=row["source"],
                    section_id=row["section_id"],
                    published_at=row["published_at"],
                    vector=vector,
                )
            )
        return candidates
