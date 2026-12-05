import json
from datetime import date, timedelta
from unittest.mock import AsyncMock, Mock

import pytest
from agents import AgentOutputSchema

from backend import daily_run, ingestion, selection, thread_matching, writer
from backend.ingestion import IngestedArticle, SourceResult
from backend.load_sample import load_sample
from backend.models import Funnel, PinnedStory
from backend.storage import BriefStore


@pytest.fixture
def pipeline(tmp_path, monkeypatch):
    store = BriefStore(tmp_path / "db")
    brief = load_sample(store)
    desk = store.load_desk(brief.desk_id)
    desk.status = "approved"
    desk.sources = desk.sources[:1]
    store.save_desk(desk)
    rows = [IngestedArticle(title=brief.stories[0].headline.text, published_at=brief.run_at,
                            article=a) for a in brief.stories[0].articles]
    monkeypatch.setattr(ingestion, "fetch_source", lambda s, *_: SourceResult(source_id=s.id, articles=rows))
    monkeypatch.setattr(daily_run.web_search, "fill_gaps", AsyncMock())

    async def select(_, run, *, source_weights):
        ids = [a.article.id for a in rows]
        return selection.ArticleSelection(
            scores={}, stories=[ids], left_out=[],
            funnel=Funnel(articles=len(ids), sources=1, languages=1, grouped_stories=1, published_stories=0),
        )

    async def draft(desk, groups):
        (sid, articles), = groups.items()
        text = articles[0].sentences[0].text
        line = {"text": text, "claim_ids": ["c1"]}
        return writer.EditionCopy.model_validate({
            "stories": [{"story_id": sid, "headline": line, "summary": [line],
                         "claims": [{"id": "c1", "text": text, "article_ids": [articles[0].id]}],
                         "why_it_matters": [{"role": r, "text": "Review the site plan."} for r in desk.roles]}],
            "talking_points": brief.talking_points,
        })

    async def recorded_checks(draft, articles):
        from backend.models import Evidence
        return [[Evidence(article_id=aid, verdict="supported", sentence_numbers=[1],
                              quote_check_passed=True, number_check_passed=True)
                 for aid in claim.article_ids] for claim in draft.claims]

    monkeypatch.setattr(daily_run.repair.claim_checker, "check_story", recorded_checks)
    monkeypatch.setattr(daily_run.timelines, "update_pinned_timelines", AsyncMock())
    monkeypatch.setattr(daily_run.anchor_audio, "generate_audio", AsyncMock())
    monkeypatch.setattr(writer, "draft_edition", draft)
    monkeypatch.setattr(selection, "select_articles", select)
    return store, brief, rows


def respond(monkeypatch, thread_id):
    result = Mock()
    result.final_output_as.return_value = thread_matching.Decision(thread_id=thread_id)
    call = AsyncMock(return_value=result)
    monkeypatch.setattr(thread_matching.Runner, "run", call)
    return call


def test_daily_match_uses_recorded_date_and_replays_same_group(pipeline, monkeypatch):
    store, brief, rows = pipeline
    original = brief.threads[0]
    original.events.reverse()  # Input order does not imply recency.
    store.save_brief(brief)
    call = respond(monkeypatch, original.id)
    first = daily_run.run_daily(store, brief.desk_id, brief.run_at)
    reader = BriefStore(store.path)
    match, = reader.load_thread_matches(first.id).stories
    assert match.status == "updated" and match.thread_id == original.id
    assert match.updated_since == date(2024, 7, 30)
    agent, data = call.await_args.args
    assert agent.model == "gpt-6-luna"
    assert json.loads(data)["threads"][0]["events"][-1]["date"] == "2024-07-30"
    assert AgentOutputSchema(agent.output_type).json_schema()["additionalProperties"] is False
    rows.reverse()
    second = daily_run.run_daily(reader, brief.desk_id, brief.run_at + timedelta(days=1))
    replay, = reader.load_thread_matches(second.id).stories
    assert replay == match.model_copy(update={"article_ids": [a.article.id for a in rows]})
    assert call.await_count == 1
    history, _ = reader.thread_history(brief.desk_id, second.run_at)
    assert history[original.id].story_ids.count(match.story_id) == 1
    published = store.latest_brief(brief.desk_id)
    assert published.id == second.id
    assert published.source_health[0].track_record.passed_checking == 1
    assert published.stories[0].updated_since == match.updated_since
    assert published.stories[0].thread_id == original.id
    assert published.threads[0].events == original.events


def test_new_thread_used_by_next_run(pipeline, monkeypatch):
    store, brief, rows = pipeline
    call = respond(monkeypatch, None)
    first = daily_run.run_daily(store, brief.desk_id, brief.run_at)
    match, = store.load_thread_matches(first.id).stories
    assert call.await_count == 1
    assert match.status == "new" and match.updated_since is None
    assert match.thread_id != brief.threads[0].id
    first_article = rows[0].article
    rows[0] = rows[0].model_copy(update={"article": first_article.model_copy(update={"id": "follow-up"})})
    respond(monkeypatch, match.thread_id)
    second = daily_run.run_daily(store, brief.desk_id, brief.run_at + timedelta(days=1))
    follow_up, = store.load_thread_matches(second.id).stories
    assert follow_up.status == "updated"
    assert follow_up.thread_id == match.thread_id
    assert follow_up.updated_since == brief.run_at.date()
    history, _ = store.thread_history(brief.desk_id, second.run_at)
    assert history[match.thread_id].story_ids == [match.story_id, follow_up.story_id]
    assert history[match.thread_id].events[0].source_url == first_article.url


def test_history_is_scoped_and_failure_preserves_selection(pipeline, monkeypatch):
    store, brief, _ = pipeline
    tomorrow = brief.run_at + timedelta(days=1)
    def add_snapshot(ident, kind, at, desk_id):
        other = brief.model_copy(deep=True, update={"id": ident, "run_at": at, "kind": kind,
                                                   "desk_id": desk_id})
        other.threads[0].id = ident
        for story in other.stories:
            if story.thread_id:
                story.thread_id = ident
        store.save_brief(other)

    store.save_desk(store.load_desk(brief.desk_id).model_copy(update={"id": "other"}))
    add_snapshot("other-thread", "normal", brief.run_at, "other")
    add_snapshot("outage-thread", "outage_test", brief.run_at, brief.desk_id)
    add_snapshot("future-thread", "normal", tomorrow, brief.desk_id)
    call = respond(monkeypatch, "other-thread")
    monkeypatch.setattr(daily_run, "uuid4", lambda: "failed")
    with pytest.raises(ValueError, match="unknown thread"):
        daily_run.run_daily(store, brief.desk_id, brief.run_at)
    assert [t["id"] for t in json.loads(call.await_args.args[1])["threads"]] == [brief.threads[0].id]
    assert store.load_article_selection("failed") is not None
    assert store.load_thread_matches("failed") is None


def test_corrected_snapshot_replaces_old_event_date(pipeline, monkeypatch):
    store, brief, _ = pipeline
    respond(monkeypatch, brief.threads[0].id)
    first = daily_run.run_daily(store, brief.desk_id, brief.run_at)
    assert store.load_thread_matches(first.id).stories[0].updated_since == date(2024, 7, 30)
    amended = brief.model_copy(deep=True, update={"id": "amended", "run_at": brief.run_at + timedelta(hours=1)})
    amended.threads[0].events[-1].date = date(2024, 7, 29)
    store.save_brief(amended)
    call = respond(monkeypatch, amended.threads[0].id)
    run = daily_run.run_daily(store, brief.desk_id, amended.run_at)
    match, = store.load_thread_matches(run.id).stories
    assert match.updated_since == date(2024, 7, 29)
    assert call.await_count == 0
    rows = pipeline[2]
    rows[0].article.id = "another-report"
    fresh = daily_run.run_daily(store, brief.desk_id, amended.run_at)
    assert store.load_thread_matches(fresh.id).stories[0].updated_since == date(2024, 7, 29)
    assert call.await_count == 1


def test_approved_pin_keeps_its_id_before_history_backfill(pipeline, monkeypatch):
    store, brief, rows = pipeline
    desk = store.load_desk(brief.desk_id)
    desk.pinned_stories = [PinnedStory(id="pin-1", note="New Johor facility")]
    desk.pinned_thread_ids = ["pin-1"]
    store.save_desk(desk)
    respond(monkeypatch, "pin-1")
    result = daily_run.run_daily(store, desk.id, brief.run_at)
    matched = store.load_thread_matches(result.id)
    story, = matched.stories
    assert (story.thread_id, story.status, story.updated_since) == ("pin-1", "new", None)
    assert matched.thread_updates[0].events == []  # A feed timestamp is not a pinned event date.
