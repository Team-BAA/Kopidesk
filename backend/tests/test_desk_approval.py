import json
from contextlib import closing
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend import desk_proposals as drafts
from backend.load_sample import load_sample
from backend.main import app
from backend.storage import BriefStore


@pytest.fixture
def setup(tmp_path, monkeypatch):
    draft_id = str(uuid4())
    path = tmp_path / "briefs.db"
    monkeypatch.setenv("KOPIDESK_DB", str(path))
    monkeypatch.setattr(drafts, "DATABASE", tmp_path / "drafts.db")
    notes = tmp_path / "sources.md"
    monkeypatch.setattr(drafts, "CANDIDATES", notes)
    data = {
        "id": draft_id, "used_candidate_list": False,
        "request": {"industry": "Data centres", "company_lens": "Johor and Australia",
                    "regions": ["Malaysia"], "roles": ["finance"], "languages": ["en"]},
        "proposal": {"sources": [], "watchlist": {"companies": ["Operator"], "customers": [],
                     "regulators": ["Regulator"]}, "signals": ["Power"], "exclusions": ["Ads"]},
        "scorecard": [],
    }
    for i, verdict in enumerate(["accept", "reject"]):
        name = f"Outlet {i}"
        data["proposal"]["sources"].append({
            "name": name, "site": f"https://example.org/{i}",
            "feed_address": f"https://example.org/{i}/feed", "type": "trade", "language": "en",
        })
        data["scorecard"].append({"name": name, "source_index": i, "source_type": "trade",
                                  "reachable": True, "verdict": verdict, "reason": "Reviewed."})
    def save():
        with closing(drafts.draft_connection()) as db, db:
            db.execute("INSERT OR REPLACE INTO desk_proposals VALUES (?, ?)",
                       (draft_id, json.dumps(data)))
    save()
    with TestClient(app) as client:
        yield client, BriefStore(path), data, save, notes


def test_approved_desk_and_backup_round_trip(setup):
    client, store, draft, _, notes = setup
    did = draft["id"]
    assert store.load_run_desk(did) is None
    sample = load_sample(store)
    assert store.load_run_desk(sample.desk_id) is None
    notes.write_text("# Sources\n## Pinned stories\n- Johor power — grid capacity\n"
                     "  matters for new sites.\n- Water reuse\n## Other\n- Ignore me\n", encoding="utf-8")
    url = f"/desks/drafts/{did}/approve"
    response = client.post(url, json={"demo_backup": True})
    assert response.status_code == 200, response.text
    desk = response.json()
    assert desk["status"] == "approved"
    assert [s["feed_address"] for s in desk["sources"]] == ["https://example.org/0/feed"]
    assert desk["watchlist"] == ["Operator", "Regulator"]
    assert [p["note"] for p in desk["pinned_stories"]] == [
        "Johor power — grid capacity matters for new sites.", "Water reuse"]
    assert desk["pinned_thread_ids"] == [p["id"] for p in desk["pinned_stories"]]
    assert client.post(url, json={"demo_backup": True}).json() == desk
    assert BriefStore(store.path).load_run_desk(did).model_dump(mode="json") == desk
    assert client.get("/desks/demo-backup").json() == desk


@pytest.mark.parametrize("change", ["incomplete", "unreachable", "no_pins"])
def test_approval_rejects_unready_demo(setup, change):
    client, store, draft, save, notes = setup
    if change != "no_pins":
        notes.write_text("## Pinned stories\n- Grid expansion\n", encoding="utf-8")
    if change == "incomplete":
        draft["scorecard"].pop()
    if change == "unreachable":
        draft["scorecard"][0]["reachable"] = False
    save()
    assert client.post(f"/desks/drafts/{draft['id']}/approve",
                       json={"demo_backup": True}).status_code == 409
    assert store.load_run_desk(draft["id"]) is None
    assert client.get("/desks/demo-backup").status_code == 404


def test_manual_pins_and_conflicting_retry(setup):
    client, store, draft, _, _ = setup
    url = f"/desks/drafts/{draft['id']}/approve"
    body = {"name": "Meeting prep", "pinned_stories": ["A reviewed story"],
            "demo_backup": True}
    assert client.get(f"/desks/{draft['id']}/approved").status_code == 404
    desk = client.post(url, json=body).json()
    assert client.get(f"/desks/{draft['id']}/approved").json() == desk
    change = client.post(url, json={**body, "name": "Different desk"})
    assert change.status_code == 409
    assert store.load_demo_backup().name == "Meeting prep"


def test_ordinary_approval_works_without_demo_notes(setup):
    client, store, draft, _, _ = setup
    response = client.post(f"/desks/drafts/{draft['id']}/approve", json={})
    assert response.status_code == 200
    assert store.load_run_desk(draft["id"]).pinned_stories == []
    assert store.load_demo_backup() is None


def test_approval_marks_only_reviewed_js_sources(setup):
    client, store, draft, _, _ = setup
    url = f"/desks/drafts/{draft['id']}/approve"
    for index in (1, 99):  # Rejected feed and unknown scorecard index.
        assert client.post(url, json={"javascript_source_indices": [index]}).status_code == 422
    result = client.post(url, json={"javascript_source_indices": [0]})
    assert result.status_code == 200
    assert store.load_run_desk(draft["id"]).sources[0].article_extractor == "crawl4ai"
