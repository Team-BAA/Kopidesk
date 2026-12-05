import asyncio
import json
from unittest.mock import AsyncMock, Mock

import pytest
from agents import AgentOutputSchema

from backend import daily_run, ingestion, selection
from backend.ingestion import IngestedArticle, IngestionRun, SourceResult
from backend.models import Article, Desk, DeskSource, Sentence
from backend.storage import BriefStore

STAMP = "2026-12-05T08:00:00+08:00"


@pytest.fixture
def desk():
    return Desk(id="retail", name="Retail", industry="E-commerce", company_lens="Marketplace",
                regions=["Malaysia"], roles=["finance"], languages=["en", "ms"], sources=[],
                signals=["Delivery costs"], watchlist=["Parcel Co"], exclusions=["Sponsored"],
                pinned_thread_ids=[], status="approved")


def item(aid, title, source, language="en", url=None, depth="full_text"):
    return IngestedArticle(title=title, published_at=STAMP, article=Article(
        id=aid, url=url or f"https://news.test/{aid}", source_id=source, outlet=source,
        language=language, source_type="trade", read_depth=depth,
        sentences=[Sentence(number=1, text=title + ".")],
    ))


@pytest.fixture
def run():
    return IngestionRun(id="daily", desk_id="retail", run_at=STAMP, sources=[
        SourceResult(source_id="daily", articles=[
            item("mirror", "Shipping fees climb", "daily", url="https://news.test/fee", depth="summary_only"),
            item("rates", "Shipping fees climb", "daily", url="https://news.test/fee"),
            item("tax", "Import tax delayed", "daily"),
            item("ad", "Sponsored offer", "daily"),
        ]),
        SourceResult(source_id="niaga", articles=[item("kos", "Kos penghantaran naik", "niaga", "ms")]),
        SourceResult(source_id="offline"),
    ])


def recorded_responses(monkeypatch, groups):
    calls = []
    assessments = {
        "Shipping fees climb": (9, "Delivery costs rise."),
        "Kos penghantaran naik": (8, "New delivery fees."),
        "Import tax delayed": (6, "Affects purchase costs."),
        "Sponsored offer": (5, "Sponsored product promotion."),
    }

    async def respond(agent, payload):
        data = json.loads(payload)
        calls.append((agent, data))
        if agent is selection.scorer:
            score, reason = assessments[data["title"]]
            output = selection.Assessment(score=score, reason=reason)
        else:
            assert agent is selection.grouper
            output = selection.StoryGroups(stories=groups)
        reply = Mock()
        reply.final_output_as.return_value = output
        return reply

    monkeypatch.setattr(selection.Runner, "run", respond)
    return calls


def test_selection_round_trip(desk, run, monkeypatch, tmp_path):
    calls = recorded_responses(monkeypatch, [["tax"], ["rates", "kos"]])
    selected = asyncio.run(selection.select_articles(desk, run, source_weights={"niaga": 1.1}))
    assert selected.stories == [["rates", "kos"], ["tax"]]
    assert {aid: assessment.score for aid, assessment in selected.scores.items()} == {
        "rates": 9, "kos": 8, "tax": 6, "ad": 5, "mirror": 0,
    }
    assert [(row.title, row.reason) for row in selected.left_out] == [
        ("Shipping fees climb", "Duplicate link to Shipping fees climb."),
        ("Sponsored offer", "Sponsored product promotion."),
    ]
    assert selected.funnel.model_dump() == {
        "articles": 5, "sources": 2, "languages": 2, "grouped_stories": 2, "published_stories": 0,
    }
    for agent, payload in calls[:-1]:
        assert agent is selection.scorer and agent.model == "gpt-6-luna"
        assert payload["desk"]["industry"] == desk.industry
        assert payload["desk"]["exclusions"] == desk.exclusions
        assert payload.get("source_weight") == (1.1 if payload["source"] == "niaga" else None)
    assert {entry["id"] for entry in calls[-1][1]} == {"rates", "kos", "tax"}

    path = tmp_path / "run.sqlite3"
    store = BriefStore(path)
    store.save_desk(desk)
    store.save_ingestion_run(run)
    assert store.load_article_selection(run.id) is None
    store.save_article_selection(run.id, selected)
    assert BriefStore(path).load_article_selection(run.id) == selected
    assert store.load_ingestion_run(run.id) == run


@pytest.mark.parametrize("groups", [
    [["rates", "kos"]],                         # missing article
    [["rates", "kos"], ["tax", "kos"]],          # repeated evidence
    [["rates", "kos"], ["tax"], ["ad"]],         # dropped article
    [["rates", "kos"], ["tax"], []],             # empty event
])
def test_invalid_story_membership_is_rejected(desk, run, monkeypatch, groups):
    recorded_responses(monkeypatch, groups)
    with pytest.raises(ValueError, match="exactly once"):
        asyncio.run(selection.select_articles(desk, run))


def test_single_story_needs_no_grouping_call(desk, run, monkeypatch):
    run.sources = run.sources[1:2]
    calls = recorded_responses(monkeypatch, [])
    selected = asyncio.run(selection.select_articles(desk, run))
    assert selected.stories == [["kos"]]
    assert [agent for agent, _ in calls] == [selection.scorer]


@pytest.mark.parametrize("model", [selection.Assessment, selection.StoryGroups])
def test_agent_schema_is_strict(model):
    assert AgentOutputSchema(model).json_schema()["additionalProperties"] is False


def test_daily_command_preserves_evidence_if_grouping_fails(desk, run, monkeypatch, tmp_path):
    source = run.sources[0]
    desk.sources = [DeskSource(id=source.source_id, name="Daily", url="https://daily.test",
                               language="en", source_type="trade")]
    store = BriefStore(tmp_path / "daily.sqlite3")
    store.save_desk(desk)
    monkeypatch.setenv("KOPIDESK_DB", str(store.path))
    monkeypatch.setattr(ingestion, "fetch_source", lambda *_: source)
    monkeypatch.setattr(daily_run.web_search, "fill_gaps", AsyncMock())
    monkeypatch.setattr(daily_run, "uuid4", lambda: run.id)
    recorded_responses(monkeypatch, [["invented"]])
    with pytest.raises(SystemExit, match=f"saved under run {run.id}"):
        daily_run.main([desk.id])
    assert store.load_ingestion_run(run.id).sources == [source]
    assert store.load_article_selection(run.id) is None
