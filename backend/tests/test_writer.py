import asyncio
import json
from unittest.mock import AsyncMock, Mock

import pytest
from agents import AgentOutputSchema
from fastapi.testclient import TestClient
from pydantic import HttpUrl

from backend import claim_checker, daily_run, ingestion, selection, thread_matching, web_search, writer
from backend.ingestion import FetchOutcome, IngestedArticle, IngestionRun, SourceResult
from backend.load_sample import load_sample
from backend.main import app
from backend.models import DeskSource, Evidence, Funnel
from backend.storage import BriefStore


@pytest.fixture
def edition(tmp_path, monkeypatch):
    path = tmp_path / "writer.sqlite3"
    monkeypatch.setenv("KOPIDESK_DB", str(path))
    store = BriefStore(path)
    sample = load_sample(store)
    desk = store.load_desk(sample.desk_id)
    desk.id = "approved-operator"
    desk.status = "approved"
    desk.roles = ["finance", "sales"]
    desk.sources.append(DeskSource(id="offline", name="Offline News", language="en",
                                   source_type="trade", url="https://offline.test"))
    store.save_desk(desk)
    sources = {s.id: SourceResult(source_id=s.id, fetches=[FetchOutcome(url=str(s.url))])
               for s in desk.sources}
    sources["offline"].fetches[0].error = "Feed unavailable."
    groups, copies = [], []
    for story in sample.stories:
        group = [article.id for article in story.articles]
        groups.append(group)
        for article in story.articles:
            sources[article.source_id].articles.append(IngestedArticle(
                title=story.headline.text, article=article, published_at=sample.run_at,
            ))
        copies.append(writer.StoryCopy(
            story_id=group[0], headline=story.headline, summary=story.summary,
            claims=[writer.FactualClaim(id=c.id, text=c.text,
                                        article_ids=[e.article_id for e in c.evidence])
                    for c in story.claims],
            why_it_matters=[writer.RoleLine(role=r, text=story.why_it_matters[r]) for r in desk.roles],
        ))
    # A sixth, lower-ranked event is available but must never reach the writer.
    left_out = sample.left_out[:1]
    for aid, title in [("sixth", "Grid connection review"), ("followup", "Utility reviews connection"),
                       ("low", left_out[0].title)]:
        item = sources["dcd"].articles[0].model_copy(deep=True)
        item.title = title
        item.article.id = aid
        item.article.url = HttpUrl(f"https://news.test/{aid}")
        sources["dcd"].articles.append(item)
    groups.append(["sixth", "followup"])
    run = IngestionRun(id="writer-run", run_at=sample.run_at, desk_id=desk.id, sources=list(sources.values()))
    selected = selection.ArticleSelection(
        stories=groups, scores={"low": selection.Assessment(score=2, reason=left_out[0].reason)},
        left_out=left_out,
        funnel=Funnel(articles=sum(len(s.articles) for s in run.sources), sources=7, languages=2,
                     grouped_stories=len(groups), published_stories=0),
    )
    matches = asyncio.run(thread_matching.match_stories(run, selected, {}, {}))
    for draft, match in zip(copies, matches.stories):
        draft.story_id = match.story_id
    monkeypatch.setattr(thread_matching, "match_stories", AsyncMock(return_value=matches))
    monkeypatch.setattr(web_search, "fill_gaps", AsyncMock())
    monkeypatch.setattr(web_search, "search_news", AsyncMock(return_value=[]))
    copy = writer.EditionCopy(stories=list(reversed(copies)), talking_points=sample.talking_points)
    response = Mock()
    response.final_output_as.return_value = copy
    runner = AsyncMock(return_value=response)
    async def replay(agent, payload, **kwargs):
        if agent is writer.writer:
            return await runner(agent, payload, **kwargs)
        assert agent is claim_checker.checker
        claims = json.loads(payload)["claims"]
        reply = Mock()
        reply.final_output_as.return_value = claim_checker.SourceVerdicts(verdicts=[
            claim_checker.ClaimVerdict(claim_number=c["number"], verdict="not_in_source",
                                       sentence_numbers=[], reason="No supporting sentence.")
            for c in claims])
        return reply

    monkeypatch.setattr(writer.Runner, "run", replay)
    monkeypatch.setattr(ingestion, "fetch_source", lambda source, *_: sources[source.id])
    monkeypatch.setattr(selection, "select_articles", AsyncMock(return_value=selected))
    monkeypatch.setattr(daily_run, "uuid4", lambda: run.id)
    return desk, run, selected, copy, runner, store


def test_writer_publishes_citations_in_rank_order(edition):
    desk, run, selected, copy, runner, store = edition
    daily_run.run_daily(store, desk.id, run.run_at)
    agent, raw = runner.await_args.args
    payload = json.loads(raw)
    assert agent.model == "gpt-6.1-terra" and agent.tools == []
    assert AgentOutputSchema(agent.output_type).json_schema()["additionalProperties"] is False
    assert payload["company_lens"] == desk.company_lens and payload["roles"] == desk.roles
    matches = store.load_thread_matches(run.id).stories[:5]
    assert [s["story_id"] for s in payload["stories"]] == [m.story_id for m in matches]
    assert payload["stories"][0]["articles"][0]["sentences"][0]["number"] == 1

    with TestClient(app) as client:
        data = client.get(f"/desks/{desk.id}/brief").json()
    saved = store.current_brief(desk.id)
    assert saved.model_dump(mode="json") == data
    assert saved.stories == [] and saved.corrections and saved.quiet_day
    assert all(c.after is None for c in saved.corrections)
    assert {c.story_id for c in saved.corrections} == {s.id for s in saved.withheld_stories}
    saved = store.load_writer_edition(desk.id, run.id)
    assert saved.id == run.id and not saved.quiet_day
    assert saved.funnel.grouped_stories == 6 and saved.funnel.published_stories == 5
    assert saved.talking_points == copy.talking_points
    assert saved.left_out[:-1] == selected.left_out
    assert [s.id for s in saved.stories] == [m.story_id for m in matches]
    assert [s.thread_id for s in saved.stories] == [m.thread_id for m in matches]
    assert all(t.events for t in saved.threads)
    for story in saved.stories:
        assert story.label == "unconfirmed" and story.checked_claim_count == 0
        assert set(story.why_it_matters) == set(desk.roles)
        assert [c.text for c in story.claims] == [c.text for c in story.draft.claims]
        assert all(c.model_dump() == {"article_id": c.article_id, "status": "pending"}
                   for claim in story.claims for c in claim.evidence)
    assert "Offline News: down" in saved.coverage_footer
    assert "1 published story found only through web search" in saved.coverage_footer
    record = next(s.track_record for s in saved.source_health if s.source_id == "dcd")
    # Both reports of the sixth event were kept at selection, but neither was published.
    assert (record.fetched, record.kept, record.used, record.passed_checking) == (4, 3, 1, 0)


def test_published_brief_explains_cutoff_once_per_group(edition, monkeypatch):
    desk, run, selected, copy, _, store = edition
    cited = {(c.text, aid) for story in copy.stories for c in story.claims for aid in c.article_ids}

    async def recorded_verdicts(claims, article):
        return {n: Evidence(article_id=article.id,
                            verdict="supported" if (text, article.id) in cited else "not_in_source",
                            sentence_numbers=[1] if (text, article.id) in cited else [],
                            reason="Recorded source assessment.") for n, text in claims.items()}

    monkeypatch.setattr(claim_checker, "_assess", recorded_verdicts)
    monkeypatch.setattr(daily_run.anchor_audio, "generate_audio", AsyncMock())
    monkeypatch.setattr(daily_run.quote_glosses, "add_glosses", AsyncMock())
    daily_run.run_daily(store, desk.id, run.run_at)

    saved = store.current_brief(desk.id)
    assert [s.id for s in saved.stories] == [m.story_id for m in store.load_thread_matches(run.id).stories[:5]]
    assert saved.funnel.grouped_stories == 6 and saved.funnel.published_stories == 5
    assert saved.funnel.articles == sum(len(source.articles) for source in run.sources)
    low, cutoff = saved.left_out
    assert (low.title, low.reason) == ("Consumer phone launch", selected.scores["low"].reason)
    assert cutoff.title == "Grid connection review"
    assert cutoff.reason == "Qualified for coverage but ranked outside the top 5 stories."


def test_quiet_day_keeps_the_one_qualifying_story(edition):
    desk, run, selected, copy, _, _ = edition
    selected.stories = selected.stories[:1]
    selected.funnel.grouped_stories = 1
    copy.stories = copy.stories[-1:]
    matches = thread_matching.match_stories.return_value
    matches.stories = matches.stories[:1]
    threads = {t.id: t for t in matches.thread_updates}
    brief = asyncio.run(writer.write_brief(desk, run, selected, matches, threads))
    assert brief.left_out == selected.left_out
    assert brief.quiet_day and len(brief.stories) == 1 and len(brief.talking_points) == 3


@pytest.mark.parametrize("fault", ["foreign citation", "unknown claim", "missing role", "missing story"])
def test_invalid_writer_output_preserves_previous_brief(edition, fault):
    desk, run, _, copy, _, store = edition
    previous = store.current_brief("sample-data-centres").model_copy(update={"desk_id": desk.id})
    store.save_brief(previous)
    story = copy.stories[0]
    if fault == "foreign citation":
        story.claims[0].article_ids = copy.stories[1].claims[0].article_ids
    elif fault == "unknown claim":
        story.summary[0].claim_ids = ["absent"]
    elif fault == "missing role":
        story.why_it_matters.pop()
    else:
        copy.stories.pop()
    with pytest.raises(ValueError) as error:
        daily_run.run_daily(store, desk.id, run.run_at)
    assert run.id in error.value.__notes__[0]
    assert store.load_article_selection(run.id) is not None
    assert store.current_brief(desk.id) == previous


def test_saved_writer_draft_passes_directly_to_checker(edition, monkeypatch):
    from backend import claim_checker

    desk, run, _, _, _, store = edition
    daily_run.run_daily(store, desk.id, run.run_at)
    story = store.load_writer_edition(desk.id, run.id).stories[0]

    async def review(agent, raw, **kwargs):
        assert agent is claim_checker.checker
        payload = json.loads(raw)
        reply = Mock()
        reply.final_output_as.return_value = claim_checker.SourceVerdicts(verdicts=[
            claim_checker.ClaimVerdict(claim_number=c["number"], verdict="not_in_source",
                                       sentence_numbers=[], reason="No supporting sentence.")
            for c in payload["claims"]
        ])
        return reply

    monkeypatch.setattr(claim_checker.Runner, "run", review)
    results = asyncio.run(claim_checker.check_story(story.draft, story.articles))
    assert [[e.article_id for e in row] for row in results] == [
        list(dict.fromkeys([*claim.article_ids, *(a.id for a in story.articles)])) for claim in story.draft.claims
    ]
    assert all(e.verdict == "not_in_source" for row in results for e in row)
