"""Update a daily brief's pinned timelines before committing its snapshot."""

from datetime import date

from backend.history_backfill import extract_events
from backend.ingestion import MALAYSIA
from backend.models import Article, Brief, PendingCitation


async def update_pinned_timelines(brief: Brief, pinned_thread_ids: list[str]) -> None:
    pinned = {thread.id: thread for thread in brief.threads if thread.id in pinned_thread_ids}
    sources: dict[str, dict[str, Article]] = {}
    checking_complete = all(
        not isinstance(citation, PendingCitation)
        for story in brief.stories for claim in story.claims for citation in claim.evidence
    )
    if checking_complete:
        for story in brief.stories:
            if story.thread_id in pinned:
                articles = sources.setdefault(story.thread_id, {})
                articles.update((article.id, article) for article in story.articles)

    today = brief.run_at.astimezone(MALAYSIA).date()
    for thread_id, articles in sources.items():
        thread = pinned[thread_id]
        events = await extract_events(thread.title, list(articles.values()), thread.events, date.min, today)
        if events:
            thread.events = sorted([*thread.events, *events], key=lambda event: event.date)

    for story in brief.stories:
        thread = pinned.get(story.thread_id)
        story.timeline_event_count = len(thread.events) if thread else 0
