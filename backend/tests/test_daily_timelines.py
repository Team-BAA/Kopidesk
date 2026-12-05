import asyncio
import json
from datetime import timedelta
from unittest.mock import AsyncMock, Mock

import pytest

from backend import daily_run, history_backfill, timelines
from backend.load_sample import load_sample
from backend.models import PendingCitation, Sentence
from backend.storage import BriefStore


@pytest.fixture
def edition(tmp_path, monkeypatch):
    store = BriefStore(tmp_path / "daily.sqlite3")
    sample = load_sample(store)
    desk = store.load_desk(sample.desk_id)
    desk.sources, desk.watchlist, desk.status = [], [], "approved"
    store.save_desk(desk)

    brief = sample.model_copy(deep=True, update={"id": "daily", "run_at": sample.run_at + timedelta(days=1)})
    story = brief.stories[0]
    text = "On 5 December 2026 the Johor campus opened its second hall."
    for article in story.articles:
        article.sentences.append(Sentence(number=10, text=text))
    story.articles[0].sentences.append(Sentence(number=11, text="On 5 December 2026 a lease was signed."))
    story.articles[0].sentences.append(Sentence(number=12, text="A cooling plant opened yesterday."))
    brief.stories[2].articles[0].sentences.append(Sentence(number=10, text="On 5 December 2026 a grid plan was released."))
    other = brief.stories[1]
    other.articles[0].sentences.append(Sentence(number=10, text="On 5 December 2026 a share sale completed."))

    monkeypatch.setattr(daily_run, "uuid4", lambda: brief.id)
    monkeypatch.setattr(daily_run.writer, "write_brief", AsyncMock(return_value=brief))
    monkeypatch.setattr(daily_run.repair, "check_brief", AsyncMock(return_value=brief))
    monkeypatch.setattr(daily_run.anchor_audio, "generate_audio", AsyncMock())
    return store, desk, sample, brief


def test_events_survive_reload_and_replay_without_changing_old_brief(edition, monkeypatch):
    store, desk, sample, brief = edition
    story = brief.stories[0]
    first, second = story.articles
    other = brief.stories[1].articles[0]
    brief.stories[1].thread_id = story.thread_id
    brief.threads[0].story_ids.append(brief.stories[1].id)
    answers = [(first.id, 10), (second.id, 10), (first.id, 11), (first.id, 12), ("unknown", 10)]
    output = Mock()
    output.final_output_as.return_value = history_backfill.Candidates(events=[
        history_backfill.Candidate(article_id=aid, sentence_number=n, date="2026-12-05")
        for aid, n in answers
    ])
    runner = AsyncMock(return_value=output)
    monkeypatch.setattr(history_backfill.Runner, "run", runner)
    daily_run.run_daily(store, desk.id, brief.run_at)

    reader = BriefStore(store.path)
    saved = reader.current_brief(desk.id)
    threads, _ = reader.thread_history(desk.id, brief.run_at)
    events = threads[story.thread_id].events
    assert saved.threads[0].events == events
    assert saved.stories[0].timeline_event_count == saved.stories[1].timeline_event_count == len(events)
    assert saved.stories[2].timeline_event_count == 0
    assert len(events) == len(sample.threads[0].events) + 2
    assert [(event.text, event.source_url) for event in events[-2:]] == [
        (first.sentences[-3].text, first.url), (first.sentences[-2].text, first.url)
    ]
    assert saved.stories[0].checked_claim_count == sample.stories[0].checked_claim_count
    assert reader.load_brief(desk.id, sample.id) == sample
    agent, raw = runner.await_args.args
    assert agent.model == "gpt-6-luna" and runner.await_count == 1
    assert {s["id"] for s in json.loads(raw)["sources"]} == {first.id, second.id, other.id}

    asyncio.run(timelines.update_pinned_timelines(saved, desk.pinned_thread_ids))
    assert saved.threads[0].events == events
    assert json.loads(runner.await_args.args[1])["existing_events"] == [e.model_dump(mode="json") for e in events]


def test_pending_check_keeps_history_without_running_extractor(edition, monkeypatch):
    store, desk, _, brief = edition
    # Even a pending citation elsewhere in the edition precedes the post-check stage.
    story = brief.stories[-1]
    story.claims[0].evidence = [PendingCitation(article_id=story.articles[0].id, status="pending")]
    runner = AsyncMock()
    monkeypatch.setattr(history_backfill.Runner, "run", runner)
    daily_run.run_daily(store, desk.id, brief.run_at)
    saved = store.current_brief(desk.id)
    assert saved.id == brief.id
    assert saved.stories[0].timeline_event_count == len(saved.threads[0].events)
    runner.assert_not_called()


def test_extractor_failure_does_not_publish_partial_timeline(edition, monkeypatch):
    store, desk, sample, brief = edition
    monkeypatch.setattr(history_backfill.Runner, "run", AsyncMock(side_effect=ConnectionError("offline")))
    with pytest.raises(ConnectionError, match="offline"):
        daily_run.run_daily(store, desk.id, brief.run_at)
    assert store.current_brief(desk.id) == sample
    assert store.load_thread_matches(brief.id) is not None
