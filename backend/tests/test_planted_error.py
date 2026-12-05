import hashlib
import json
import sqlite3
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from backend import claim_checker, planted_error, repair
from backend.code_checks import apply_code_checks
from backend.load_sample import load_sample
from backend.main import app
from backend.models import Correction
from backend.storage import BriefStore


@pytest.fixture
def saved(tmp_path, monkeypatch):
    path = tmp_path / "desk.db"
    monkeypatch.setenv("KOPIDESK_DB", str(path))
    store = BriefStore(path)
    return store, load_sample(store)


@pytest.mark.parametrize("archived", [False, True])
def test_switch_edits_one_draft_and_reuses_a_checked_snapshot(saved, monkeypatch, archived):
    store, normal = saved
    target = next(s for s in normal.stories if s.id == "malaysia-investment")
    original = target.draft.claims[0].text
    if archived:
        store.save_writer_edition(normal)
        target.timeline_event_count = 2
        store.save_brief(normal)

    async def replay(agent, payload, **kwargs):
        reply = Mock()
        if agent is claim_checker.checker:
            sentences = json.loads(payload)["sentences"]
            assert sentences in [[s.model_dump() for s in a.sentences] for a in target.articles]
            cited = sentences == [s.model_dump() for s in target.articles[0].sentences]
            reply.final_output_as.return_value = claim_checker.SourceVerdicts(verdicts=[{
                "claim_number": 1, "verdict": "supported" if cited else "not_in_source",
                "sentence_numbers": [1] if cited else [], "reason": "Assessment from the recorded excerpt.",
            }])
        else:
            assert agent is repair.repairer
            reply.final_output_as.return_value = repair.Rewrite(text=original)
        return reply

    calls = AsyncMock(side_effect=replay)
    monkeypatch.setattr(claim_checker.Runner, "run", calls)
    url = f"/desks/{normal.desk_id}/demo/plant-an-error"
    with TestClient(app) as client:
        response = client.put(url, json={"enabled": True})
        assert response.status_code == 200, response.text
        demo = response.json()
        assert demo["kind"] == "planted_error_test"
        planted, = [c for c in demo["corrections"] if c["planted"]]
        assert planted["story_id"] == target.id and planted["after"] == original
        assert sum(a != b for a, b in zip(planted["before"], original, strict=True)) == 1
        assert planted["evidence"][0]["verdict"] == "contradicted"
        assert not planted["evidence"][0]["number_check_passed"]
        assert [s for s in demo["stories"] if s["id"] != target.id] == [
            s.model_dump(mode="json") for s in normal.stories if s.id != target.id]
        assert all(c.model_dump(mode="json") in demo["corrections"] for c in normal.corrections)
        assert store.current_brief(normal.desk_id).id == demo["id"]
        assert store.latest_brief(normal.desk_id) == normal
        assert next(s for s in demo["stories"] if s["id"] == target.id)["timeline_event_count"] == target.timeline_event_count
        assert client.put(url, json={"enabled": False}).json() == normal.model_dump(mode="json")
        assert client.put(url, json={"enabled": True}).json() == demo
        assert client.post(f"/desks/{normal.desk_id}/demo/reset").json() == normal.model_dump(mode="json")
        assert [c.args[0] for c in calls.await_args_list] == [
            claim_checker.checker, claim_checker.checker, repair.repairer, claim_checker.checker, claim_checker.checker]
        assert client.put(url, json={"enabled": False}).status_code == 200
        assert store.current_brief(normal.desk_id) == normal


def test_frozen_snapshot_replays_only_for_its_original_content(saved, monkeypatch):
    store, normal = saved
    # Reproduce the serialized fields in the original presentation database.
    frozen = normal.model_dump(mode="json", exclude={"run_metrics", "quote_glosses"})
    for source in frozen["source_health"]:
        del source["extractor"], source["underperforming"]
    def compact(data):
        return json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    with sqlite3.connect(store.path) as db:
        db.execute("UPDATE briefs SET payload=? WHERE id=?", (compact(frozen), normal.id))
    del frozen["audio"]
    old_id = "plant-" + hashlib.sha256(compact(frozen).encode()).hexdigest()
    store.save_brief(normal.model_copy(update={"id": old_id, "kind": "planted_error_test"}))
    build = AsyncMock(side_effect=AssertionError("Frozen snapshot should replay offline"))
    monkeypatch.setattr(planted_error, "build_snapshot", build)
    url = f"/desks/{normal.desk_id}/demo/plant-an-error"
    with TestClient(app) as client:
        assert client.put(url, json={"enabled": True}).json()["id"] == old_id
        build.assert_not_awaited()
        client.put(url, json={"enabled": False})
        updated = store.latest_brief(normal.desk_id)
        updated.coverage_footer += " Revised coverage."
        store.save_brief(updated)
        build.side_effect = planted_error.HTTPException(409, "New snapshot required.")
        assert client.put(url, json={"enabled": True}).status_code == 409
        build.assert_awaited_once()


@pytest.mark.parametrize("failure", ["missing correction", "omitted figure"])
def test_failed_repair_cannot_select_or_store_a_demo(saved, monkeypatch, failure):
    store, normal = saved

    async def failed(story):
        repaired = normal.stories[1].model_copy(deep=True)
        if failure == "missing correction":
            return repaired, []
        changed = story.draft.claims[0].text
        evidence = apply_code_checks(changed, repaired.articles[0], repaired.claims[0].evidence[0])
        repaired.claims[0].text = "AWS plans to invest in Malaysia."
        return repaired, [Correction(story_id=story.id, before=changed, after=repaired.claims[0].text,
                                     evidence=[evidence])]

    monkeypatch.setattr(repair, "check_one_story", failed)
    with TestClient(app) as client:
        response = client.put(f"/desks/{normal.desk_id}/demo/plant-an-error", json={"enabled": True})
    assert response.status_code == 409
    assert store.current_brief(normal.desk_id) == normal
    assert store.latest_brief(normal.desk_id, "planted_error_test") is None


def test_no_checked_number_is_an_explicit_unavailable_result(saved, monkeypatch):
    store, normal = saved
    empty = normal.model_copy(deep=True)
    empty.stories = []
    empty.funnel.published_stories = 0
    empty.corrections = []
    store.save_brief(empty)
    check = AsyncMock()
    monkeypatch.setattr(repair, "check_one_story", check)
    with TestClient(app) as client:
        assert client.put(f"/desks/{normal.desk_id}/demo/plant-an-error", json={"enabled": True}).status_code == 409
        assert client.put("/desks/missing/demo/plant-an-error", json={"enabled": False}).status_code == 404
    check.assert_not_awaited()


@pytest.mark.parametrize("action", ["off", "reset", "outage"])
def test_a_late_repair_cannot_override_another_control(saved, action):
    store, normal = saved
    demo = normal.model_copy(update={"kind": "planted_error_test", "id": "late"})
    assert store.begin_planted_error(normal.desk_id, "first")
    if action == "off":
        store.disable_planted_error(normal.desk_id)
    elif action == "reset":
        store.reset_selection(normal.desk_id)
    else:
        outage = normal.model_copy(update={"kind": "outage_test"})
        store.save_brief(outage)
        store.select_demo_brief(normal.desk_id, outage.kind, outage.id)
    assert not store.finish_planted_error(normal, demo, "first")
    assert store.current_brief(normal.desk_id).kind == ("outage_test" if action == "outage" else "normal")
    assert store.latest_brief(normal.desk_id, "planted_error_test") is None
