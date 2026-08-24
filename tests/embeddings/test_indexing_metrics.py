from __future__ import annotations

from clipping_juridico.embeddings.indexing import compute_throughput


def test_compute_throughput_zero_when_no_elapsed() -> None:
    articles_per_minute, chunks_per_minute = compute_throughput(10, 20, 0.0)
    assert articles_per_minute == 0.0
    assert chunks_per_minute == 0.0


def test_compute_throughput_positive() -> None:
    # 5 artigos e 15 chunks em 60 segundos = 5 artigos/min e 15 chunks/min.
    articles_per_minute, chunks_per_minute = compute_throughput(5, 15, 60.0)
    assert articles_per_minute == 5.0
    assert chunks_per_minute == 15.0
