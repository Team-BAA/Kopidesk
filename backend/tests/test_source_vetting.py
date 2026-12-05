import json
from contextlib import closing
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend import desk_proposals as desks
from backend import source_fetch as fetch
from backend import source_vetting as vet
from backend.main import app


def rss():
    now = datetime.now(UTC)
    items = []
    for age in [9, 4, 3, 2, 1, 0, 0, -2]:
        date = (now - timedelta(days=age)).isoformat()
        items.append(f"<item><title>Article {age}</title><pubDate>{date}</pubDate></item>")
    return ("<rss version='2.0'><channel>" + "".join(items) + "</channel></rss>").encode()


@pytest.fixture
def draft(tmp_path, monkeypatch):
    monkeypatch.setattr(desks, "DATABASE", tmp_path / "drafts.db")
    data = {
        "id": str(uuid4()), "request": {"industry": "Retail", "company_lens": "Operator",
        "regions": ["Malaysia"], "languages": ["en"], "roles": ["finance"]},
        "used_candidate_list": False,
        "proposal": {"watchlist": {"companies": [], "customers": [], "regulators": []},
                     "signals": ["Demand"], "exclusions": ["Ads"], "sources": [
                         {"name": "Press", "type": "trade", "language": "en",
                          "site": "https://press.test/", "feed_address": "https://press.test/rss"},
                         {"name": "Other", "type": "general", "language": "en",
                          "site": "https://other.test/", "feed_address": None},
                     ]},
    }
    # Previously saved #13 draft, with no scorecard field.
    with closing(desks.draft_connection()) as db, db:
        db.execute("INSERT INTO desk_proposals VALUES (?, ?)", (data["id"], json.dumps(data)))
    return "/desks/drafts/" + data["id"]


def test_scorecard_roundtrip_and_resume(draft, monkeypatch):
    client = TestClient(app)
    def read(url):
        if url == "https://other.test/":
            # The first row can be polled before the second is finished.
            assert len(client.get(draft).json()["scorecard"]) == 1
            raise fetch.SourceUnavailable("Access denied by robots.txt.")
        return rss() if url.endswith("/rss") else b"Site"
    monkeypatch.setattr(vet, "read_public", read)
    result = Mock()
    result.final_output_as.return_value = vet.Assessment(
        relevance=8, verdict="accept", reason="Recent coverage matches the desk."
    )
    run = AsyncMock(return_value=result)
    monkeypatch.setattr(vet.Runner, "run", run)

    response = client.post(draft + "/vet")
    assert response.status_code == 200, response.text
    first, second = response.json()["scorecard"]
    assert first["fresh"] and first["reachable"]
    assert first["posts_last_7_days"] == first["sample_size"] == 5
    assert first["verdict"] == "accept" and first["relevance"] == 8
    assert second["verdict"] == "reject" and not second["reachable"]
    assert response.json()["status"] == "draft"
    assert client.get(draft).json() == client.post(draft + "/vet").json() == response.json()
    run.assert_awaited_once()
    agent, payload = run.await_args.args
    assert agent.model == "gpt-6.2-sol"
    assert [a["title"] for a in json.loads(payload)["articles"]] == [
        f"Article {age}" for age in range(5)
    ]


def test_redirect_checks_destination_robots_before_fetch(monkeypatch):
    responses = {
        "https://press.test/robots.txt": (404, {}, b""),
        "https://press.test/rss": (302, {"location": "https://other.test/feed"}, b""),
        "https://other.test/robots.txt": (200, {}, b"User-agent: *\nDisallow: /feed"),
    }
    monkeypatch.setattr(fetch, "_fetch", lambda url, period: responses[url])
    with pytest.raises(fetch.SourceUnavailable, match="robots"):
        fetch.read_public("https://press.test/rss")


def test_private_targets_rejected():
    with pytest.raises(fetch.SourceUnavailable, match="public"):
        fetch.read_public("http://127.0.0.1/feed")


def test_stale_atom_and_unknown_feed(draft, monkeypatch):
    old = (datetime.now(UTC) - timedelta(days=8)).isoformat()
    atom = f"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>a</id>
    <title>Archived news</title><updated>{old}</updated></entry></feed>""".encode()
    def read(url):
        return atom if url.endswith("/rss") else b"Home"
    monkeypatch.setattr(vet, "read_public", read)
    result = Mock()
    result.final_output_as.return_value = vet.Assessment(
        relevance=3, verdict="reject", reason="Only one old article."
    )
    monkeypatch.setattr(vet.Runner, "run", AsyncMock(return_value=result))
    rows = TestClient(app).post(draft + "/vet").json()["scorecard"]
    assert rows[0]["fresh"] is False and rows[0]["posts_last_7_days"] == 0
    assert rows[0]["sample_size"] == 1
    assert rows[1]["reachable"] and rows[1]["fresh"] is None
    assert rows[1]["verdict"] == "reject" and rows[1]["relevance"] is None
