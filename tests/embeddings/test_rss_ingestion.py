from __future__ import annotations

from urllib.error import HTTPError, URLError

from clipping_juridico.embeddings.models import ArticleForIndexing
from clipping_juridico.embeddings.rss_ingestion import (
    build_ingestion_coverage,
    classify_extraction_failure,
    extract_clean_text_from_html,
    extract_google_news_embedded_url,
    ingest_rss_to_records,
    parse_rss_xml,
    resolve_article_url,
    retry_article_extraction,
)


def test_parse_rss_xml_reads_items() -> None:
    xml = """
    <rss><channel>
      <item>
        <title>Noticia 1</title>
        <link>https://example.org/1</link>
        <description>Resumo 1</description>
        <source>Fonte A</source>
        <pubDate>Mon, 24 Aug 2026 10:00:00 GMT</pubDate>
      </item>
      <item>
        <title>Noticia 2</title>
        <link>https://example.org/2</link>
      </item>
    </channel></rss>
    """

    items = parse_rss_xml(xml, limit=10)
    assert len(items) == 2
    assert items[0].title == "Noticia 1"
    assert items[0].summary == "Resumo 1"


def test_extract_google_news_embedded_url() -> None:
    url = "https://news.google.com/rss/articles/CBMiPWh0dHBzOi8vZXhhbXBsZS5vcmcvbm90aWNpYT9xPTEyM9IBAA?oc=5&url=https%3A%2F%2Fexample.org%2Fnoticia"
    extracted = extract_google_news_embedded_url(url)
    assert extracted == "https://example.org/noticia"


def test_extract_clean_text_from_html_fallback() -> None:
    html = """
    <html><head><style>.x{}</style><script>var a=1;</script></head>
    <body>
      <h1>Titulo</h1>
      <p>Primeiro paragrafo.</p>
      <p>Segundo paragrafo.</p>
    </body></html>
    """
    text = extract_clean_text_from_html(html)
    assert "Primeiro paragrafo." in text
    assert "Segundo paragrafo." in text
    assert "var a=1" not in text


def test_extract_google_news_embedded_url_with_u_param() -> None:
    url = "https://news.google.com/rss/articles/abc?u=https%3A%2F%2Fexample.com%2Freportagem"
    extracted = extract_google_news_embedded_url(url)
    assert extracted == "https://example.com/reportagem"


def test_classify_extraction_failure_http_codes() -> None:
    paywall_error = HTTPError(url="https://x", code=402, msg="Payment Required", hdrs=None, fp=None)
    blocked_error = HTTPError(url="https://x", code=403, msg="Forbidden", hdrs=None, fp=None)
    generic_error = HTTPError(url="https://x", code=500, msg="Server Error", hdrs=None, fp=None)

    assert classify_extraction_failure(paywall_error) == "paywall"
    assert classify_extraction_failure(blocked_error) == "blocked"
    assert classify_extraction_failure(generic_error) == "error"


def test_classify_extraction_failure_url_error() -> None:
    timeout_error = URLError("timed out")
    dns_error = URLError("name or service not known")

    assert classify_extraction_failure(timeout_error) == "blocked"
    assert classify_extraction_failure(dns_error) == "error"


def test_resolve_article_url_prefers_embedded_candidate(monkeypatch) -> None:
    calls: list[str] = []

    def fake_fetch_final_url(url: str, timeout_seconds: int = 20) -> str:
        calls.append(url)
        if "example.com" in url:
            return "https://example.com/final"
        raise RuntimeError("failed")

    monkeypatch.setattr("clipping_juridico.embeddings.rss_ingestion.fetch_final_url", fake_fetch_final_url)

    resolved = resolve_article_url(
        "https://news.google.com/rss/articles/abc?url=https%3A%2F%2Fexample.com%2Fraw",
        timeout_seconds=5,
    )

    assert resolved == "https://example.com/final"
    assert calls[0] == "https://example.com/raw"


def test_ingest_rss_auto_classifies_section(monkeypatch) -> None:
        xml = """
        <rss><channel>
            <item>
                <title>Decisao impacta trabalhadores do Bradesco</title>
                <link>https://example.org/1</link>
                <description>Direitos de bancarios em debate</description>
                <source>valor</source>
            </item>
        </channel></rss>
        """

        monkeypatch.setattr("clipping_juridico.embeddings.rss_ingestion.fetch_url_text", lambda *args, **kwargs: xml)
        monkeypatch.setattr("clipping_juridico.embeddings.rss_ingestion.resolve_article_url", lambda *args, **kwargs: "https://example.org/1")
        monkeypatch.setattr(
                "clipping_juridico.embeddings.rss_ingestion.fetch_url_text_with_status",
                lambda *args, **kwargs: ("<html><body>texto de bancarios</body></html>", 200),
        )

        records = ingest_rss_to_records("https://feed", limit=1, auto_classify_section=True)
        assert len(records) == 1
        assert records[0].section_id == "bancario"


def test_ingest_rss_can_disable_auto_classification(monkeypatch) -> None:
        xml = """
        <rss><channel>
            <item>
                <title>Decisao impacta trabalhadores do Bradesco</title>
                <link>https://example.org/1</link>
                <description>Direitos de bancarios em debate</description>
                <source>valor</source>
            </item>
        </channel></rss>
        """

        monkeypatch.setattr("clipping_juridico.embeddings.rss_ingestion.fetch_url_text", lambda *args, **kwargs: xml)
        monkeypatch.setattr("clipping_juridico.embeddings.rss_ingestion.resolve_article_url", lambda *args, **kwargs: "https://example.org/1")
        monkeypatch.setattr(
                "clipping_juridico.embeddings.rss_ingestion.fetch_url_text_with_status",
                lambda *args, **kwargs: ("<html><body>texto de bancarios</body></html>", 200),
        )

        records = ingest_rss_to_records("https://feed", limit=1, auto_classify_section=False)
        assert len(records) == 1
        assert records[0].section_id is None

def test_build_ingestion_coverage_counts_sections_and_statuses(monkeypatch) -> None:
    xml = """
    <rss><channel>
      <item>
        <title>Decisao impacta trabalhadores do Bradesco</title>
        <link>https://example.org/1</link>
        <description>Direitos de bancarios em debate</description>
        <source>valor</source>
      </item>
      <item>
        <title>Outra noticia sem tema claro</title>
        <link>https://example.org/2</link>
      </item>
    </channel></rss>
    """

    monkeypatch.setattr("clipping_juridico.embeddings.rss_ingestion.fetch_url_text", lambda *args, **kwargs: xml)
    monkeypatch.setattr("clipping_juridico.embeddings.rss_ingestion.resolve_article_url", lambda *args, **kwargs: "https://example.org/1")
    monkeypatch.setattr(
        "clipping_juridico.embeddings.rss_ingestion.fetch_url_text_with_status",
        lambda *args, **kwargs: ("<html><body>texto</body></html>", 200),
    )

    records = ingest_rss_to_records("https://feed", limit=2, auto_classify_section=True)
    coverage = build_ingestion_coverage(records)

    assert coverage.total_records == 2
    assert coverage.classified_records == 1
    assert coverage.unclassified_records == 1
    assert coverage.per_section["bancario"] == 1


def test_retry_article_extraction_recovers_from_blocked(monkeypatch) -> None:
    article = ArticleForIndexing(
        article_id="a1",
        title="Titulo",
        summary="Resumo",
        source="fonte",
        section_id="bancario",
        published_at="2026-08-24T00:00:00+00:00",
        clean_text=None,
        content_hash="old-hash",
        extraction_status="blocked",
        original_url="https://example.org/a1",
    )

    monkeypatch.setattr(
        "clipping_juridico.embeddings.rss_ingestion.fetch_url_text_with_status",
        lambda *args, **kwargs: ("<html><body>texto completo recuperado</body></html>", 200),
    )

    record = retry_article_extraction(article)
    assert record.extraction_status == "ok"
    assert "texto completo recuperado" in record.clean_text or "texto" in record.clean_text