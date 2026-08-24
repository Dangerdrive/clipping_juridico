from __future__ import annotations

from dataclasses import dataclass

from clipping_juridico.embeddings.retrieval import RetrievalHit


@dataclass(slots=True)
class RetrievalMetrics:
    recall_at_k: float
    precision_at_k: float
    mrr: float


def _safe_div(numerator: float, denominator: float) -> float:
    if denominator == 0:
        return 0.0
    return numerator / denominator


def evaluate_hits_at_k(hits: list[RetrievalHit], relevant_article_ids: set[str], k: int) -> RetrievalMetrics:
    limited = hits[:k]
    retrieved_ids = [hit.article_id for hit in limited]
    relevant_retrieved = sum(1 for article_id in retrieved_ids if article_id in relevant_article_ids)

    recall = _safe_div(relevant_retrieved, len(relevant_article_ids))
    precision = _safe_div(relevant_retrieved, len(limited))

    reciprocal_rank = 0.0
    for idx, article_id in enumerate(retrieved_ids, start=1):
        if article_id in relevant_article_ids:
            reciprocal_rank = 1.0 / idx
            break

    return RetrievalMetrics(recall_at_k=recall, precision_at_k=precision, mrr=reciprocal_rank)


def aggregate_metrics(metrics: list[RetrievalMetrics]) -> RetrievalMetrics:
    if not metrics:
        return RetrievalMetrics(recall_at_k=0.0, precision_at_k=0.0, mrr=0.0)

    recall = sum(item.recall_at_k for item in metrics) / len(metrics)
    precision = sum(item.precision_at_k for item in metrics) / len(metrics)
    mrr = sum(item.mrr for item in metrics) / len(metrics)
    return RetrievalMetrics(recall_at_k=recall, precision_at_k=precision, mrr=mrr)
