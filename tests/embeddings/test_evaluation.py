from __future__ import annotations

from clipping_juridico.embeddings.evaluation import aggregate_metrics, evaluate_hits_at_k
from clipping_juridico.embeddings.retrieval import RetrievalHit


def _hit(article_id: str, score: float) -> RetrievalHit:
    return RetrievalHit(
        article_id=article_id,
        chunk_id=None,
        title=None,
        source=None,
        section_id=None,
        published_at=None,
        chunk_text=None,
        semantic_score=score,
        lexical_score=0.0,
        final_score=score,
    )


def test_evaluate_hits_at_k_basic_metrics() -> None:
    hits = [_hit("a1", 0.9), _hit("a2", 0.8), _hit("a3", 0.7)]
    metrics = evaluate_hits_at_k(hits=hits, relevant_article_ids={"a2", "a3", "a9"}, k=2)

    assert metrics.recall_at_k == 1 / 3
    assert metrics.precision_at_k == 1 / 2
    assert metrics.mrr == 1 / 2


def test_aggregate_metrics_mean() -> None:
    items = [
        evaluate_hits_at_k([_hit("x", 1.0)], {"x"}, 1),
        evaluate_hits_at_k([_hit("y", 1.0)], {"z"}, 1),
    ]
    aggregate = aggregate_metrics(items)
    assert aggregate.recall_at_k == 0.5
    assert aggregate.precision_at_k == 0.5
    assert aggregate.mrr == 0.5
