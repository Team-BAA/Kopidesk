import asyncio
import json
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from backend import outage_demo, replacements, source_vetting
from backend.desk_proposals import Source
from backend.load_sample import load_sample
from backend.main import app
from backend.storage import BriefStore


@pytest.fixture
def stage(tmp_path, monkeypatch):
    path = tmp_path / "replacement.db"
    monkeypatch.setenv("KOPIDESK_DB", str(path))
    store = BriefStore(path)
    normal = load_sample(store)
    desk = store.load_desk(normal.desk_id)
    desk.status = "approved"
    store.save_desk(desk)
    source = desk.sources[0]
    demo = normal.model_copy(deep=True, update={"kind": "outage_test", "id": outage_demo.snapshot_id(normal.id, source.id)})
    demo.source_health[0].status = "down"
    store.save_brief(demo)
    candidate = Source(name="New outlet", type="trade", site="https://news.test",
                       feed_address="https://news.test/rss", language=source.language)
    found = Mock(raw_responses=[SimpleNamespace(output=[SimpleNamespace(type="web_search_call", status="completed")])])
    found.final_output_as.return_value = candidate
    rated = Mock()
    rated.final_output_as.return_value = source_vetting.Assessment(relevance=9, verdict="accept", reason="Relevant coverage.")
    async def respond(agent, raw):
        assert agent.model == "gpt-6.2-sol"
        if agent.output_type == Source:
            assert json.loads(raw)["replace"]["id"] == source.id
            assert agent.tools[0].name == "web_search"
            return found
        assert agent.output_type == source_vetting.Assessment
        assert json.loads(raw)["articles"][0]["title"] == "New campus"
        return rated
    runner = AsyncMock(side_effect=respond)
    monkeypatch.setattr(replacements.Runner, "run", runner)
    published = format_datetime(datetime.now(UTC) - timedelta(hours=1), usegmt=True)
    feed = f"""<rss version="2.0"><channel><item><title>New campus</title>
      <pubDate>{published}</pubDate></item></channel></rss>""".encode()
    monkeypatch.setattr(source_vetting, "read_public", lambda url: feed)
    with TestClient(app) as client:
        yield store, client, desk, normal, demo, candidate, runner


def test_prepared_card_approve_ignore_reset_and_stale_tabs(stage):
    store, client, desk, normal, demo, _, model = stage
    src = desk.sources[0]
    root = f"/desks/{desk.id}"
    cards = root + "/replacements"
    outage = root + f"/demo/sources/{src.id}/outage"
    asyncio.run(replacements.prepare_candidate(store, desk.id, src.id, demo))
    assert model.await_count == 2
    assert client.get(cards).json()["cards"] == []
    assert client.post(outage).is_success
    view = client.get(cards).json()
    card, = view["cards"]
    assert card["score"]["sample_size"] == 1 and card["score"]["relevance"] == 9
    query = {"scope": view["scope"]}
    decide = cards + "/" + card["id"]
    assert client.post(decide + "/ignore", params=query).json()["cards"][0]["state"] == "ignored"
    assert store.load_run_desk(desk.id) == desk
    assert client.post(decide + "/approve", params=query).status_code == 409
    assert client.post(root + "/demo/reset").is_success
    assert client.post(outage).is_success
    assert client.post(decide + "/approve", params=query).status_code == 409
    query = {"scope": client.get(cards).json()["scope"]}
    for _ in range(2):
        result = client.post(decide + "/approve", params=query)
        assert result.is_success and result.json()["cards"][0]["state"] == "approved"
    changed = store.load_run_desk(desk.id)
    assert changed.sources[0].name == "New outlet" and changed.sources[1:] == desk.sources[1:]
    assert changed.sources[0].id != src.id and str(changed.sources[0].feed_address) == "https://news.test/rss"
    assert store.load_brief(desk.id, demo.id, demo.kind) == demo
    assert store.latest_brief(desk.id) == normal
    assert client.post(root + "/demo/reset").is_success
    assert store.load_run_desk(desk.id) == desk and client.get(cards).json()["cards"] == []
    assert model.await_count == 2


def test_normal_underperformer_vets_once_and_rejected_feed_cannot_be_approved(stage, monkeypatch):
    store, client, desk, normal, _, _, runner = stage
    src = desk.sources[0]
    normal.source_health[0].track_record.kept = 0
    store.save_brief(normal)
    root = f"/desks/{desk.id}/replacements"
    assert src.id not in client.get(root).json()["eligible"]
    previous = normal.model_copy(update={"id": "previous-normal", "run_at": normal.run_at - timedelta(days=1)})
    store.save_brief(previous)
    assert src.id not in client.get(root).json()["eligible"]
    normal.source_health[0].underperforming = True
    store.save_brief(normal)
    assert src.id in client.get(root).json()["eligible"]
    query = {"scope": client.get(root).json()["scope"]}
    monkeypatch.setattr(source_vetting, "read_public", Mock(side_effect=source_vetting.SourceUnavailable("Down")))
    result = client.post(root + f"/{src.id}/suggest", params=query)
    card, = result.json()["cards"]
    assert card["score"]["verdict"] == "reject" and not card["score"]["reachable"]
    assert client.post(root + f"/{src.id}/suggest", params=query).json() == result.json()
    assert client.post(root + f"/{card['id']}/approve", params=query).status_code == 409
    assert store.load_run_desk(desk.id) == desk
    assert client.post(root + f"/{desk.sources[1].id}/suggest", params=query).status_code == 409
    runner.assert_awaited_once()


def test_reset_during_search_discards_the_result(stage, monkeypatch):
    store, client, desk, _, _, _, _ = stage
    root = f"/desks/{desk.id}"
    sid = desk.sources[0].id
    client.post(root + f"/demo/sources/{sid}/outage")
    scope = client.get(root + "/replacements").json()["scope"]
    research = replacements.research
    async def reset_during_research(desk, source):
        store.reset_selection(desk.id)
        return await research(desk, source)
    monkeypatch.setattr(replacements, "research", reset_during_research)
    result = client.post(root + f"/replacements/{sid}/suggest", params={"scope": scope})
    assert result.status_code == 409 and store.load_run_desk(desk.id) == desk
    assert client.get(root + "/replacements").json()["cards"] == []


def test_normal_approval_persists_across_reset(stage):
    store, client, desk, normal, _, candidate, runner = stage
    source = desk.sources[0]
    normal.source_health[0].status = "down"
    store.save_brief(normal)
    root = f"/desks/{desk.id}"
    cards = root + "/replacements"
    scope = {"scope": client.get(cards).json()["scope"]}
    response = client.post(cards + f"/{source.id}/suggest", params=scope)
    card, = response.json()["cards"]
    assert client.post(cards + f"/{card['id']}/approve", params=scope).is_success
    assert client.post(root + "/demo/reset").is_success
    changed = store.load_run_desk(desk.id)
    assert changed.sources[0].name == candidate.name and changed.sources[1:] == desk.sources[1:]
    assert store.latest_brief(desk.id) == normal and runner.await_count == 2
