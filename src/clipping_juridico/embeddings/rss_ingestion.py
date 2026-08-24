from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from html import unescape
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, unquote, urlparse
from urllib.request import Request, urlopen
import re
import uuid
import xml.etree.ElementTree as ET

from clipping_juridico.embeddings.models import ArticleForIndexing, IngestionRecord
from clipping_juridico.embeddings.preprocessing import normalize_text, sha256_text
from clipping_juridico.embeddings.section_classifier import SectionRule, classify_section


SCRIPT_STYLE_RE = re.compile(r"<(script|style)[^>]*>.*?</\1>", flags=re.IGNORECASE | re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")
PAYWALL_RE = re.compile(
    r"assine|assinatura|subscriber|subscribe|paywall|conteudo exclusivo|conteudo premium",
    flags=re.IGNORECASE,
)


@dataclass(slots=True)
class RSSItem:
    title: str
    link: str
    summary: str | None
    source: str | None
    published_at: str | None


def fetch_url_text(url: str, timeout_seconds: int = 20) -> str:
    req = Request(url, headers={"User-Agent": "Mozilla/5.0 clipping-juridico/0.1"})
    with urlopen(req, timeout=timeout_seconds) as response:
        return response.read().decode("utf-8", errors="ignore")


def fetch_url_text_with_status(url: str, timeout_seconds: int = 20) -> tuple[str, int | None]:
    req = Request(url, headers={"User-Agent": "Mozilla/5.0 clipping-juridico/0.1"})
    with urlopen(req, timeout=timeout_seconds) as response:
        status = getattr(response, "status", None)
        return response.read().decode("utf-8", errors="ignore"), status


def fetch_final_url(url: str, timeout_seconds: int = 20) -> str:
    req = Request(url, headers={"User-Agent": "Mozilla/5.0 clipping-juridico/0.1"})
    with urlopen(req, timeout=timeout_seconds) as response:
        return response.geturl()


def parse_rss_xml(xml_text: str, limit: int = 100) -> list[RSSItem]:
    root = ET.fromstring(xml_text)
    items: list[RSSItem] = []

    for node in root.findall(".//item"):
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        summary = (node.findtext("description") or "").strip() or None
        source = (node.findtext("source") or "").strip() or None
        published_at = (node.findtext("pubDate") or "").strip() or None
        if title and link:
            items.append(
                RSSItem(
                    title=title,
                    link=link,
                    summary=summary,
                    source=source,
                    published_at=published_at,
                )
            )
        if len(items) >= limit:
            break

    return items


def extract_google_news_embedded_url(url: str) -> str | None:
    parsed = urlparse(url)
    query = parse_qs(parsed.query)

    for key in ("url", "u", "q", "redirect", "continue"):
        if key in query and query[key]:
            candidate = unquote(query[key][0])
            if candidate.startswith("http://") or candidate.startswith("https://"):
                return candidate

    encoded_http_match = re.search(r"https?%3A%2F%2F[^&]+", url)
    if encoded_http_match:
        candidate = unquote(encoded_http_match.group(0))
        if candidate.startswith("http://") or candidate.startswith("https://"):
            return candidate

    plain_http_match = re.search(r"https?://[^&]+", url)
    if plain_http_match and "news.google.com" not in plain_http_match.group(0):
        return plain_http_match.group(0)

    return None


def classify_extraction_failure(error: Exception, html_text: str | None = None) -> str:
    if isinstance(error, HTTPError):
        if error.code in {401, 402}:
            return "paywall"
        if error.code in {403, 407, 429, 451}:
            return "blocked"
        return "error"

    if isinstance(error, URLError):
        reason = str(error.reason).lower()
        if "timed out" in reason or "forbidden" in reason:
            return "blocked"
        return "error"

    if html_text and PAYWALL_RE.search(html_text):
        return "paywall"

    return "error"


def resolve_article_url(url: str, timeout_seconds: int = 20) -> str:
    embedded = extract_google_news_embedded_url(url)
    candidates = [candidate for candidate in [embedded, url] if candidate]

    for candidate in candidates:
        try:
            return fetch_final_url(candidate, timeout_seconds=timeout_seconds)
        except Exception:
            continue

    return embedded or url


def extract_clean_text_from_html(html: str) -> str:
    # Prefer trafilatura when available; fallback to a deterministic tag-stripper.
    try:
        import trafilatura

        extracted = trafilatura.extract(html, include_comments=False, include_tables=False)
        if extracted:
            return normalize_text(extracted)
    except Exception:
        pass

    content = SCRIPT_STYLE_RE.sub(" ", html)
    content = TAG_RE.sub(" ", content)
    content = unescape(content)
    return normalize_text(content)


def _article_id_from_url(url: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, url))


@dataclass(slots=True)
class IngestionCoverage:
    total_records: int
    classified_records: int
    unclassified_records: int
    per_section: dict[str, int]
    per_status: dict[str, int]


def ingest_rss_to_records(
    feed_url: str,
    limit: int = 100,
    default_section_id: str | None = None,
    timeout_seconds: int = 20,
    auto_classify_section: bool = True,
    section_rules: tuple[SectionRule, ...] | None = None,
) -> list[IngestionRecord]:
    rss_xml = fetch_url_text(feed_url, timeout_seconds=timeout_seconds)
    items = parse_rss_xml(rss_xml, limit=limit)

    records: list[IngestionRecord] = []
    now_iso = datetime.now(timezone.utc).isoformat()

    for item in items:
        resolved_url = resolve_article_url(item.link, timeout_seconds=timeout_seconds)
        extraction_status = "ok"
        clean_text: str | None = None
        http_status: int | None = None

        try:
            html, http_status = fetch_url_text_with_status(resolved_url, timeout_seconds=timeout_seconds)
            paywall_detected = PAYWALL_RE.search(html) is not None
            if paywall_detected:
                extraction_status = "paywall"
                clean_text = item.summary
            else:
                clean_text = extract_clean_text_from_html(html)

            if not clean_text and extraction_status != "paywall":
                extraction_status = "empty"
        except Exception as exc:
            clean_text = item.summary
            extraction_status = classify_extraction_failure(exc)

            if isinstance(exc, HTTPError):
                http_status = exc.code

        base_text = clean_text or item.summary or item.title
        content_hash = sha256_text(normalize_text(base_text))

        section_id = default_section_id
        if not section_id and auto_classify_section:
            section_id = classify_section(
                title=item.title,
                summary=item.summary,
                clean_text=clean_text,
                source=item.source,
                original_url=resolved_url,
                rules=section_rules,
            )

        records.append(
            IngestionRecord(
                article_id=_article_id_from_url(resolved_url),
                title=item.title,
                summary=item.summary,
                source=item.source,
                original_url=resolved_url,
                section_id=section_id,
                published_at=item.published_at or now_iso,
                clean_text=clean_text,
                content_hash=content_hash,
                extraction_status=extraction_status,
                http_status=http_status,
            )
        )

    return records


def retry_article_extraction(
    article: ArticleForIndexing,
    timeout_seconds: int = 20,
) -> IngestionRecord:
    extraction_status = "ok"
    clean_text: str | None = None
    http_status: int | None = None

    try:
        html, http_status = fetch_url_text_with_status(article.original_url or "", timeout_seconds=timeout_seconds)
        paywall_detected = PAYWALL_RE.search(html) is not None
        if paywall_detected:
            extraction_status = "paywall"
            clean_text = article.summary
        else:
            clean_text = extract_clean_text_from_html(html)

        if not clean_text and extraction_status != "paywall":
            extraction_status = "empty"
    except Exception as exc:
        clean_text = article.summary
        extraction_status = classify_extraction_failure(exc)
        if isinstance(exc, HTTPError):
            http_status = exc.code

    base_text = clean_text or article.summary or article.title
    content_hash = sha256_text(normalize_text(base_text))

    return IngestionRecord(
        article_id=article.article_id,
        title=article.title,
        summary=article.summary,
        source=article.source,
        original_url=article.original_url,
        section_id=article.section_id,
        published_at=article.published_at,
        clean_text=clean_text,
        content_hash=content_hash,
        extraction_status=extraction_status,
        http_status=http_status,
    )


def build_ingestion_coverage(records: list[IngestionRecord]) -> IngestionCoverage:
    per_section: dict[str, int] = {}
    per_status: dict[str, int] = {}
    classified_records = 0

    for record in records:
        if record.section_id:
            classified_records += 1
            per_section[record.section_id] = per_section.get(record.section_id, 0) + 1
        per_status[record.extraction_status] = per_status.get(record.extraction_status, 0) + 1

    return IngestionCoverage(
        total_records=len(records),
        classified_records=classified_records,
        unclassified_records=len(records) - classified_records,
        per_section=per_section,
        per_status=per_status,
    )
