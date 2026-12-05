"""Fetch a desk source and freeze the evidence used by later pipeline steps."""

import re
from calendar import timegm
from collections.abc import Callable
from datetime import UTC, datetime, timedelta, timezone
from html.parser import HTMLParser
from io import BytesIO
from typing import Literal
from urllib.parse import urldefrag, urljoin
from uuid import NAMESPACE_URL, uuid5

import feedparser
import trafilatura
from pydantic import AwareDatetime, Field, HttpUrl

from backend import source_fetch
from backend.browser_extraction import rendered_article_text
from backend.models import Article, ArticleExtractor, DeskSource, ReadDepth, Record, RunMetrics, Sentence, SourceHealth
from backend.source_fetch import SourceUnavailable, read_public


MALAYSIA = timezone(timedelta(hours=8))
SENTENCE_END = re.compile(r"""(?:[。！？]+|[.!?]+(?=["'”’)\]]*(?:\s|$)))["'”’」』）)\]]*""")


class IngestedArticle(Record):
    title: str
    published_at: AwareDatetime
    article: Article


class FetchOutcome(Record):
    kind: Literal["fetch", "outlet_search"] = "fetch"
    extractor: ArticleExtractor | None = None
    attempted_at: AwareDatetime | None = None
    attempt: int = 1
    url: str | None
    error: str | None = None


class SourceResult(Record):
    source_id: str
    fetches: list[FetchOutcome] = Field(default_factory=list)
    articles: list[IngestedArticle] = Field(default_factory=list)


class IngestionRun(Record):
    id: str
    desk_id: str
    run_at: AwareDatetime
    window_start: AwareDatetime | None = None
    sources: list[SourceResult]
    source_health: list[SourceHealth] = Field(default_factory=list)
    coverage_footer: str = ""
    search_errors: dict[str, str] = Field(default_factory=dict)
    run_metrics: RunMetrics | None = None


def article_id(source_id: str, url: str, depth: ReadDepth, sentences: list[Sentence]) -> str:
    # A publisher can edit the same URL. Give changed evidence its own citation target.
    evidence_key = "\n".join([source_id, url, depth, *(s.text for s in sentences)])
    return str(uuid5(NAMESPACE_URL, evidence_key))


def numbered_sentences(text: str) -> list[Sentence]:
    parts = []
    for line in text.splitlines():
        start = 0
        for end in SENTENCE_END.finditer(line):
            parts.append(line[start:end.end()].strip())
            start = end.end()
        parts.append(line[start:].strip())
    return [Sentence(number=i, text=part) for i, part in enumerate(filter(None, parts), 1)]


class _FeedText(HTMLParser):
    """Keep inline text together and separate feed summary paragraphs."""

    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in {"br", "p", "div", "li"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"p", "div", "li"}:
            self.parts.append("\n")


def _summary(entry) -> str:
    value = entry.get("summary", "")
    if entry.get("summary_detail", {}).get("type") == "text/plain":
        return value
    parser = _FeedText()
    parser.feed(value)
    parser.close()
    return "".join(parser.parts)


def _recent_entries(feed, feed_url: str, run_at: datetime, cutoff: datetime):
    seen = set()
    for entry in feed.entries:
        date = entry.get("published_parsed") or entry.get("updated_parsed")
        link = entry.get("link")
        if not date or not link or not entry.get("title", "").strip():
            continue
        try:
            posted = datetime.fromtimestamp(timegm(date), UTC).astimezone(MALAYSIA)
            url = HttpUrl(urldefrag(urljoin(feed_url, link)).url)
        except (ValueError, OverflowError, OSError):
            continue
        if not cutoff <= posted <= run_at or url.username or url.password or url in seen:
            continue
        seen.add(url)
        yield entry, str(url), posted


def _article_text(url: str, *, fresh: bool) -> str:
    page = source_fetch.read_public_resource(url, fresh=fresh)
    if page.status != 200:
        raise SourceUnavailable(f"Expected a complete article (HTTP 200), received HTTP {page.status}.")
    try:
        text = trafilatura.extract(page.body, url=url, include_comments=False)
    except Exception as exc:
        # An extractor failure is local to this article; retain the feed evidence.
        raise SourceUnavailable(f"Article extraction failed: {exc}") from exc
    if not text or not text.strip():
        raise SourceUnavailable("No article text extracted.")
    return text


def _feed(url: str, *, fresh: bool):
    body = read_public(url, fresh=fresh)
    feed = feedparser.parse(BytesIO(body.lstrip()), response_headers={
        "content-location": url, "content-type": "application/xml",
    })
    if not feed.version or (feed.bozo and not feed.entries):
        raise SourceUnavailable("Could not parse an RSS or Atom feed.")
    return feed


def _with_retry[T](url: str, fetch: Callable[..., T], result: SourceResult, *,
                   extractor: ArticleExtractor | None = None) -> T | None:
    for attempt in (1, 2):
        outcome = FetchOutcome(url=url, attempt=attempt, attempted_at=datetime.now(UTC), extractor=extractor)
        result.fetches.append(outcome)
        try:
            return fetch(url, fresh=attempt == 2)
        except SourceUnavailable as exc:
            outcome.error = str(exc)
    return None


def simulate_outage(source: DeskSource) -> SourceResult:
    """Exercise the same two attempts without contacting the disabled feed."""
    def unavailable(url: str, *, fresh: bool) -> None:
        raise SourceUnavailable("Simulated outage (test).")

    result = SourceResult(source_id=source.id)
    _with_retry(str(source.feed_address or source.url), unavailable, result)
    return result


def fetch_source(source: DeskSource, run_at: datetime, since: datetime | None = None) -> SourceResult:
    result = SourceResult(source_id=source.id)
    if source.feed_address is None:
        result.fetches.append(FetchOutcome(url=None, error="Missing feed address."))
        return result
    feed_url = str(source.feed_address)
    feed = _with_retry(feed_url, _feed, result)
    if feed is None:
        return result
    extract = rendered_article_text if source.article_extractor == "crawl4ai" else _article_text
    for entry, url, posted in _recent_entries(feed, feed_url, run_at, since or run_at - timedelta(hours=48)):
        text = _with_retry(url, extract, result, extractor=source.article_extractor)
        depth = "full_text"
        if text is None:
            text = _summary(entry)
            depth = "summary_only"
        sentences = numbered_sentences(text)
        if not sentences:
            continue
        article = Article(
            id=article_id(source.id, url, depth, sentences), source_id=source.id,
            outlet=source.name, url=url, language=source.language, source_type=source.source_type,
            read_depth=depth, sentences=sentences,
        )
        result.articles.append(IngestedArticle(title=entry.title.strip(), published_at=posted,
                                               article=article))
    return result
