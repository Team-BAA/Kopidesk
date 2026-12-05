"""Resolve outstanding fetch failures and freeze the desk's coverage for the writer."""

from datetime import UTC, datetime, timedelta

from agents import AgentsException
from openai import OpenAIError

from backend import web_search
from backend.ingestion import FetchOutcome, IngestionRun, SourceResult, article_id
from backend.models import Desk, DeskSource, PendingCitation, SourceHealth, Story, TrackRecord


UNDERPERFORMING_RUNS = 3
UNDERPERFORMING_WEIGHT = 0.9


def underperforming_sources(window: list[list[SourceHealth]]) -> set[str]:
    if len(window) < UNDERPERFORMING_RUNS:
        return set()
    unused = [{row.source_id for row in rows
               if (row.track_record.fetched or row.track_record.failures) and row.track_record.used == 0}
              for rows in window]
    return set.intersection(*unused)


def record_article_use(run: IngestionRun, kept: set[str], stories: list[Story]) -> list[SourceHealth]:
    used = set()
    passed = set()
    for story in stories:
        full_text = {article.id for article in story.articles if article.read_depth == "full_text"}
        for claim in story.claims:
            for evidence in claim.evidence:
                if isinstance(evidence, PendingCitation):
                    used.add(evidence.article_id)  # Writer edition only.
                elif evidence.verdict == "supported" and evidence.quote_check_passed and evidence.number_check_passed:
                    used.add(evidence.article_id)
                    if evidence.article_id in full_text:
                        passed.add(evidence.article_id)

    urls_by_source = {source.source_id: {
        item.article.id: web_search.article_url(str(item.article.url)) for item in source.articles
    } for source in run.sources}
    health = []
    for row in run.source_health:
        urls = urls_by_source.get(row.source_id, {})
        record = TrackRecord(fetched=len(set(urls.values())),
                             kept=len({urls[i] for i in urls.keys() & kept}),
                             passed_checking=len({urls[i] for i in urls.keys() & passed}),
                             used=len({urls[i] for i in urls.keys() & used}),
                             failures=row.track_record.failures)
        health.append(row.model_copy(update={"track_record": record}))
    return health


async def _source_health(desk: Desk, source: DeskSource, result: SourceResult,
                         run: IngestionRun, seen: set[str | None]) -> SourceHealth:
    last_by_url = {(web_search.article_url(f.url) if f.url else None): f for f in result.fetches}
    failures = [f for f in last_by_url.values() if f.error]
    fallback = "retry" if any(f.attempt == 2 for f in result.fetches) else None
    status = "ok"
    reason = None
    if failures:
        reason = "; ".join(dict.fromkeys(f.error for f in failures))
        host = source.url.host.removeprefix("www.")
        search = FetchOutcome(kind="outlet_search", url=str(source.url), attempted_at=datetime.now(UTC))
        result.fetches.append(search)
        try:
            hits = await web_search.search_news(
                f"{source.name}: {desk.industry}", desk=desk, since=run.window_start or run.run_at - timedelta(hours=24),
                until=run.run_at, domain=host,
            )
        except (web_search.SearchUnavailable, AgentsException, OpenAIError) as exc:
            detail = str(exc) if isinstance(exc, web_search.SearchUnavailable) else type(exc).__name__
            search.error = f"Outlet search failed: {detail}."
            hits = []
        else:
            if not hits:
                search.error = "Outlet search returned no usable coverage."
        used_search = any(item.article.read_depth == "web_search" for item in result.articles)
        for item in hits:
            article = item.article
            url = web_search.article_url(str(article.url))
            if article.language != source.language:
                continue
            used_search = True
            if url in seen:
                continue
            seen.add(url)
            # Domain searches may find a regional subdomain of the configured outlet.
            stored = article.model_copy(update={
                "id": article_id(source.id, str(article.url), "web_search", article.sentences),
                "source_id": source.id, "outlet": source.name, "source_type": source.source_type,
            })
            result.articles.append(item.model_copy(update={"article": stored}))
        status = "degraded" if result.articles or used_search else "down"
        fallbacks = []
        if any(a.article.read_depth == "summary_only" for a in result.articles):
            fallbacks.append("summary_only")
        if used_search:
            fallbacks.append("web_search")
        if not used_search and hits:
            search.error = "Outlet search supplied no articles in this source language."
        if search.error:
            reason += " " + search.error
        fallback = ", ".join(fallbacks) or "web_search attempted"
    attempted = [f.attempted_at for f in result.fetches if f.attempted_at]
    return SourceHealth(
        source_id=source.id, outlet=source.name, status=status,
        last_fetch=max(attempted, default=None), fallback=fallback, reason=reason,
        extractor=next((f.extractor for f in result.fetches if f.extractor), None),
        track_record=TrackRecord(
            fetched=len({web_search.article_url(str(a.article.url)) for a in result.articles}), kept=0, passed_checking=0,
            used=0, failures=len(failures),
        ),
    )


async def record_health(desk: Desk, run: IngestionRun) -> None:
    results = {result.source_id: result for result in run.sources}
    seen = {web_search.article_url(str(item.article.url))
            for result in run.sources for item in result.articles}
    for source in desk.sources:
        row = await _source_health(desk, source, results[source.id], run, seen)
        run.source_health.append(row)
    available = sum(row.status != "down" for row in run.source_health)
    notes = [f"{available} of {len(desk.sources)} desk sources available"]
    for row in run.source_health:
        if row.fallback or row.status != "ok":
            fallback = f" ({row.fallback.replace('_', ' ')})" if row.fallback else ""
            notes.append(f"{row.outlet}: {row.status}{fallback}")
    run.coverage_footer = ". ".join(notes) + "."
