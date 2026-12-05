from datetime import timedelta
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from backend import outage_demo, web_search
from backend.load_sample import load_sample
from backend.main import app
from backend.storage import BriefStore


def test_outage_controls_read_frozen_brief_and_reset(tmp_path, monkeypatch):
    path = tmp_path / "desk.db"
    monkeypatch.setenv("KOPIDESK_DB", str(path))
    store = BriefStore(path)
    normal = load_sample(store)
    desk = store.load_desk(normal.desk_id)
    desk.status = "approved"
    store.save_desk(desk)
    source = desk.sources[0]
    demo = normal.model_copy(deep=True)
    demo.id = outage_demo.snapshot_id(normal.id, source.id)
    demo.kind = "outage_test"
    next(row for row in demo.source_health if row.source_id == source.id).underperforming = True
    demo.coverage_footer = "Outage test. Stored coverage with the feed off."
    store.save_brief(demo)
    prefix = f"/desks/{desk.id}"
    stage = prefix + f"/demo/sources/{source.id}"
    search = AsyncMock(return_value=[])
    monkeypatch.setattr(web_search, "search_news", search)
    with TestClient(app) as client:
        assert client.get(prefix + "/demo/outage-sources").json() == [
            {"source_id": source.id, "name": source.name, "brief_id": demo.id}
        ]
        assert client.get(prefix + "/brief").json()["id"] == normal.id
        assert client.post(stage + "/rerun").status_code == 409
        assert client.post(prefix + "/demo/sources/missing/outage").status_code == 404
        assert client.post(prefix + f"/demo/sources/{desk.sources[1].id}/outage").status_code == 409
        assert client.post(stage + "/outage").json()["kind"] == "outage_test"
        assert client.get(prefix + "/brief").json()["id"] == demo.id
        search.assert_not_awaited()
        row = client.post(stage + "/rerun").json()
        assert row["source_id"] == source.id and row["status"] == "down"
        assert row["underperforming"] is True
        assert search.await_count == 1 and search.await_args.kwargs["domain"] == source.url.host.removeprefix("www.")
        assert row in client.get(prefix + "/source-health").json()
        assert row in client.get(prefix + "/brief").json()["source_health"]
        assert store.load_brief(desk.id, demo.id, "outage_test") == demo
        assert client.get(prefix + "/brief").json()["coverage_footer"] == demo.coverage_footer
        replacement = desk.model_copy(deep=True)
        replacement.sources.pop()
        replacement.company_lens = "Updated lens during rehearsal"
        store.save_desk(replacement)
        planted = normal.model_copy(update={"kind":"planted_error_test"})
        store.save_brief(planted)
        store.select_demo_brief(desk.id, planted.kind, planted.id)
        assert client.post(prefix + "/demo/reset").json()["id"] == normal.id
        assert client.get(prefix + "/brief").json() == normal.model_dump(mode="json")
        restored = store.load_desk(desk.id)
        assert restored.sources == desk.sources and restored.company_lens == replacement.company_lens
        assert client.post(stage + "/rerun").status_code == 409
        assert client.post(prefix + "/demo/reset").status_code == 200


def test_prepare_runs_the_feed_off_in_isolation(tmp_path, monkeypatch):
    store = BriefStore(tmp_path / "db")
    normal = load_sample(store)
    desk = store.load_desk(normal.desk_id)
    source = desk.sources[0]
    desk.sources, desk.watchlist, desk.status = [source], [], "approved"
    store.save_desk(desk)
    search = AsyncMock(return_value=[])
    monkeypatch.setattr(web_search, "search_news", search)
    def forbid(*args, **kwargs):
        raise AssertionError("Disabled feed was contacted")
    monkeypatch.setattr(outage_demo.ingestion, "fetch_source", forbid)
    monkeypatch.setattr(outage_demo.daily_run, "uuid4", lambda: "isolated-run")
    since = normal.run_at - timedelta(days=7)
    store.save_ingestion_run(outage_demo.ingestion.IngestionRun(
        id=normal.id, desk_id=desk.id, run_at=normal.run_at, window_start=since, sources=[]
    ))
    prepared = outage_demo.prepare(store, desk.id, source.id, normal.run_at + timedelta(hours=1))
    assert prepared.kind == "outage_test" and prepared.stories == [] and prepared.audio == {}
    assert "Simulated outage (test)" in prepared.coverage_footer
    assert prepared.source_health[0].status == "down"
    assert store.current_brief(desk.id) == normal
    assert store.load_ingestion_run("isolated-run") is None
    assert store.load_brief(desk.id, "isolated-run", "normal") is None
    assert outage_demo.prepare(store, desk.id, source.id, normal.run_at) == prepared
    search.assert_awaited_once()
    assert search.await_args.kwargs["since"] == since
    assert search.await_args.kwargs["until"] == normal.run_at


def test_reset_during_outlet_search_discards_late_health(tmp_path, monkeypatch):
    monkeypatch.setenv("KOPIDESK_DB", str(tmp_path / "db"))
    store = BriefStore(tmp_path / "db")
    normal = load_sample(store)
    desk = store.load_desk(normal.desk_id)
    desk.status = "approved"
    store.save_desk(desk)
    source = desk.sources[0]
    demo = normal.model_copy(update={"id": outage_demo.snapshot_id(normal.id, source.id),
                                     "kind": "outage_test"})
    store.save_brief(demo)
    async def reset_while_searching(*args, **kwargs):
        store.reset_selection(desk.id)
        return []
    monkeypatch.setattr(web_search, "search_news", reset_while_searching)
    prefix = f"/desks/{desk.id}/demo/sources/{source.id}"
    with TestClient(app) as client:
        assert client.post(prefix + "/outage").status_code == 200
        assert client.post(prefix + "/rerun").status_code == 409
    assert store.current_brief(desk.id) == normal
