from __future__ import annotations

import argparse
import json
import logging
import time
from pathlib import Path

from clipping_juridico.embeddings.config import ChunkingConfig, EmbeddingConfig, IndexingConfig
from clipping_juridico.embeddings.evaluation import aggregate_metrics, evaluate_hits_at_k
from clipping_juridico.embeddings.indexing import IndexingService
from clipping_juridico.embeddings.models import IngestionRecord
from clipping_juridico.embeddings.providers.sentence_transformers import SentenceTransformersProvider
from clipping_juridico.embeddings.repository import EmbeddingsRepository
from clipping_juridico.embeddings.rss_ingestion import (
    build_ingestion_coverage,
    ingest_rss_to_records,
    retry_article_extraction,
)
from clipping_juridico.embeddings.retrieval import HybridRetriever
from clipping_juridico.embeddings.section_classifier import load_section_rules_from_json

logger = logging.getLogger("clipping_juridico.embeddings")


def _max_rss_mb() -> float:
    try:
        import resource

        # ru_maxrss e expresso em KB no Linux.
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    except Exception:
        return 0.0


def setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Embeddings pipeline CLI")
    parser.add_argument(
        "command",
        choices=[
            "init-db",
            "import-jsonl",
            "ingest-rss",
            "retry-failed",
            "backup-db",
            "index",
            "benchmark",
            "search",
            "evaluate",
        ],
        help="Action to execute",
    )
    parser.add_argument("--db-path", default="data/sqlite/clipping.db", help="SQLite database path")
    parser.add_argument("--model", default="intfloat/multilingual-e5-small", help="Embedding model name")
    parser.add_argument("--model-version", default="latest", help="Embedding model version")
    parser.add_argument("--batch-size", type=int, default=16, help="Embedding batch size")
    parser.add_argument("--query", default="", help="Search query for retrieval")
    parser.add_argument("--top-k", type=int, default=10, help="Number of hits returned")
    parser.add_argument("--semantic-weight", type=float, default=0.7, help="Weight for semantic score in hybrid ranking")
    parser.add_argument("--section-id", default=None, help="Optional section filter")
    parser.add_argument("--date-from", default=None, help="Optional published_at lower bound")
    parser.add_argument("--date-to", default=None, help="Optional published_at upper bound")
    parser.add_argument("--input-file", default=None, help="Input JSONL file for import-jsonl command")
    parser.add_argument("--eval-file", default=None, help="Evaluation JSON file for evaluate command")
    parser.add_argument("--k", type=int, default=10, help="Cutoff k for evaluation metrics")
    parser.add_argument(
        "--feed-url",
        default="https://news.google.com/rss?hl=pt-BR&gl=BR&ceid=BR:pt-419",
        help="RSS feed URL for ingest-rss command",
    )
    parser.add_argument("--max-items", type=int, default=100, help="Maximum RSS items to ingest")
    parser.add_argument("--timeout-seconds", type=int, default=20, help="HTTP timeout for RSS ingestion")
    parser.add_argument(
        "--disable-auto-classify-section",
        action="store_true",
        help="Disable automatic section_id classification during RSS ingestion",
    )
    parser.add_argument(
        "--default-section-id",
        default=None,
        help="Optional default section_id for all imported records",
    )
    parser.add_argument(
        "--section-rules-file",
        default="config/section_rules.json",
        help="JSON file with section classification rules",
    )
    parser.add_argument(
        "--retry-limit",
        type=int,
        default=100,
        help="Maximum failed articles to retry in retry-failed command",
    )
    parser.add_argument(
        "--backup-path",
        default=None,
        help="Target path for backup-db command",
    )
    parser.add_argument(
        "--benchmark-limit",
        type=int,
        default=50,
        help="Articles limit for benchmark command",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )
    return parser


def _read_jsonl_records(file_path: Path) -> list[IngestionRecord]:
    records: list[IngestionRecord] = []
    for line_number, raw_line in enumerate(file_path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        payload = json.loads(line)

        missing = [key for key in ["article_id", "title", "content_hash"] if not payload.get(key)]
        if missing:
            raise ValueError(f"Missing required fields at line {line_number}: {', '.join(missing)}")

        records.append(
            IngestionRecord(
                article_id=payload["article_id"],
                title=payload["title"],
                summary=payload.get("summary"),
                source=payload.get("source"),
                original_url=payload.get("original_url"),
                section_id=payload.get("section_id"),
                published_at=payload.get("published_at"),
                clean_text=payload.get("clean_text"),
                content_hash=payload["content_hash"],
                extraction_status=payload.get("extraction_status", "ok"),
                http_status=payload.get("http_status"),
            )
        )
    return records


def _dispatch(args: argparse.Namespace) -> None:
    indexing_cfg = IndexingConfig(sqlite_path=Path(args.db_path))
    embedding_cfg = EmbeddingConfig(model_name=args.model, model_version=args.model_version, batch_size=args.batch_size)
    chunking_cfg = ChunkingConfig()

    repository = EmbeddingsRepository(indexing_cfg.sqlite_path)

    if args.command == "init-db":
        repository.init_schema()
        print(f"Schema initialized at {indexing_cfg.sqlite_path}")
        return

    if args.command == "import-jsonl":
        if not args.input_file:
            raise ValueError("--input-file is required for import-jsonl command")
        input_path = Path(args.input_file)
        if not input_path.exists():
            raise FileNotFoundError(f"Input file not found: {input_path}")

        repository.init_schema()
        records = _read_jsonl_records(input_path)
        imported = repository.upsert_records(records)
        print(f"Imported records: {imported}")
        return

    if args.command == "ingest-rss":
        repository.init_schema()

        section_rules = None
        if not args.disable_auto_classify_section:
            rules_path = Path(args.section_rules_file)
            if rules_path.exists():
                section_rules = load_section_rules_from_json(rules_path)

        records = ingest_rss_to_records(
            feed_url=args.feed_url,
            limit=args.max_items,
            default_section_id=args.default_section_id,
            timeout_seconds=args.timeout_seconds,
            auto_classify_section=not args.disable_auto_classify_section,
            section_rules=section_rules,
        )
        imported = repository.upsert_records(records)
        logger.info("ingested_records=%d", imported)

        for record in records:
            attempt_number = repository.next_attempt_number(record.article_id)
            repository.log_extraction_attempt(
                article_id=record.article_id,
                attempt_number=attempt_number,
                extraction_status=record.extraction_status,
                http_status=record.http_status,
            )

        coverage = build_ingestion_coverage(records)
        print("Coverage summary")
        print(f"  total={coverage.total_records}")
        print(f"  classified={coverage.classified_records}")
        print(f"  unclassified={coverage.unclassified_records}")
        print(f"  per_section={coverage.per_section}")
        print(f"  per_status={coverage.per_status}")
        return

    if args.command == "retry-failed":
        repository.init_schema()
        failed = repository.failed_articles(limit=args.retry_limit)
        updated = 0
        retried = 0

        for article in failed:
            retried += 1
            record = retry_article_extraction(article, timeout_seconds=args.timeout_seconds)
            repository.upsert_records([record])
            attempt_number = repository.next_attempt_number(record.article_id)
            repository.log_extraction_attempt(
                article_id=record.article_id,
                attempt_number=attempt_number,
                extraction_status=record.extraction_status,
                http_status=record.http_status,
            )
            if record.extraction_status == "ok":
                updated += 1

        logger.info("retried_articles=%d recovered_to_ok=%d", retried, updated)
        print(f"Retried articles: {retried}")
        print(f"Recovered to ok: {updated}")
        return

    if args.command == "backup-db":
        if not args.backup_path:
            raise ValueError("--backup-path is required for backup-db command")
        repository.init_schema()
        backup_file = repository.backup_to(Path(args.backup_path))
        logger.info("backup_created path=%s", backup_file)
        print(f"Backup created at {backup_file}")
        return

    if args.command == "index":
        provider = SentenceTransformersProvider(
            model_name=embedding_cfg.model_name,
            batch_size=embedding_cfg.batch_size,
            normalize_embeddings=embedding_cfg.normalize_vectors,
        )
        service = IndexingService(
            repository=repository,
            provider=provider,
            indexing_cfg=indexing_cfg,
            embedding_cfg=embedding_cfg,
            chunking_cfg=chunking_cfg,
        )
        report = service.run()
        logger.info(
            "indexing_finished scanned=%d indexed=%d skipped=%d chunks=%d",
            report.scanned_articles,
            report.indexed_articles,
            report.skipped_articles,
            report.generated_chunks,
        )
        print(
            "Indexing finished: "
            f"scanned={report.scanned_articles}, "
            f"indexed={report.indexed_articles}, "
            f"skipped={report.skipped_articles}, "
            f"chunks={report.generated_chunks}"
        )
        return

    if args.command == "benchmark":
        provider = SentenceTransformersProvider(
            model_name=embedding_cfg.model_name,
            batch_size=embedding_cfg.batch_size,
            normalize_embeddings=embedding_cfg.normalize_vectors,
        )
        benchmark_cfg = IndexingConfig(
            sqlite_path=indexing_cfg.sqlite_path,
            max_articles_per_run=args.benchmark_limit,
        )
        service = IndexingService(
            repository=repository,
            provider=provider,
            indexing_cfg=benchmark_cfg,
            embedding_cfg=embedding_cfg,
            chunking_cfg=chunking_cfg,
        )
        report = service.run()
        max_rss_mb = _max_rss_mb()

        logger.info(
            "benchmark_finished elapsed=%.3f articles_per_minute=%.2f chunks_per_minute=%.2f max_rss_mb=%.1f",
            report.elapsed_seconds,
            report.articles_per_minute,
            report.chunks_per_minute,
            max_rss_mb,
        )
        print("Benchmark")
        print(f"  model={embedding_cfg.model_name}")
        print(f"  elapsed_seconds={report.elapsed_seconds:.3f}")
        print(f"  indexed_articles={report.indexed_articles}")
        print(f"  generated_chunks={report.generated_chunks}")
        print(f"  articles_per_minute={report.articles_per_minute:.2f}")
        print(f"  chunks_per_minute={report.chunks_per_minute:.2f}")
        print(f"  max_rss_mb={max_rss_mb:.1f}")
        return

    if args.command == "search":
        if not args.query.strip():
            raise ValueError("--query is required for search command")

        provider = SentenceTransformersProvider(
            model_name=embedding_cfg.model_name,
            batch_size=embedding_cfg.batch_size,
            normalize_embeddings=embedding_cfg.normalize_vectors,
        )
        retriever = HybridRetriever(
            repository=repository,
            provider=provider,
            model_name=embedding_cfg.model_name,
            model_version=embedding_cfg.model_version,
        )
        results = retriever.search(
            query=args.query,
            top_k=args.top_k,
            semantic_weight=args.semantic_weight,
            section_id=args.section_id,
            date_from=args.date_from,
            date_to=args.date_to,
        )

        logger.info("search_query=%r top_k=%d results=%d", args.query, args.top_k, len(results))
        print(f"Results: {len(results)}")
        for idx, item in enumerate(results, start=1):
            preview = (item.chunk_text or "").replace("\n", " ")[:180]
            print(
                f"{idx:02d}. article_id={item.article_id} "
                f"score={item.final_score:.4f} "
                f"sem={item.semantic_score:.4f} "
                f"lex={item.lexical_score:.4f} "
                f"section={item.section_id} "
                f"date={item.published_at} "
                f"source={item.source}\n"
                f"    title={item.title}\n"
                f"    chunk={preview}"
            )
        return

    if args.command == "evaluate":
        if not args.eval_file:
            raise ValueError("--eval-file is required for evaluate command")
        eval_path = Path(args.eval_file)
        if not eval_path.exists():
            raise FileNotFoundError(f"Evaluation file not found: {eval_path}")

        provider = SentenceTransformersProvider(
            model_name=embedding_cfg.model_name,
            batch_size=embedding_cfg.batch_size,
            normalize_embeddings=embedding_cfg.normalize_vectors,
        )
        retriever = HybridRetriever(
            repository=repository,
            provider=provider,
            model_name=embedding_cfg.model_name,
            model_version=embedding_cfg.model_version,
        )

        payload = json.loads(eval_path.read_text(encoding="utf-8"))
        query_items = payload.get("queries", [])
        metrics_per_query = []

        for item in query_items:
            query = item["query"]
            relevant_ids = set(item["relevant_article_ids"])
            hits = retriever.search(
                query=query,
                top_k=max(args.k, args.top_k),
                semantic_weight=args.semantic_weight,
                section_id=item.get("section_id") or args.section_id,
                date_from=item.get("date_from") or args.date_from,
                date_to=item.get("date_to") or args.date_to,
            )
            metrics = evaluate_hits_at_k(hits=hits, relevant_article_ids=relevant_ids, k=args.k)
            metrics_per_query.append(metrics)
            print(
                f"query={query}\n"
                f"  recall@{args.k}={metrics.recall_at_k:.4f}\n"
                f"  precision@{args.k}={metrics.precision_at_k:.4f}\n"
                f"  mrr={metrics.mrr:.4f}"
            )

        aggregate = aggregate_metrics(metrics_per_query)
        print("Aggregate")
        print(f"  recall@{args.k}={aggregate.recall_at_k:.4f}")
        print(f"  precision@{args.k}={aggregate.precision_at_k:.4f}")
        print(f"  mrr={aggregate.mrr:.4f}")
        return

    raise ValueError(f"Unknown command: {args.command}")


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    setup_logging(verbose=args.verbose)

    started = time.perf_counter()
    try:
        _dispatch(args)
    finally:
        elapsed = time.perf_counter() - started
        logger.info("command=%s completed_in_seconds=%.3f", args.command, elapsed)


if __name__ == "__main__":
    main()
