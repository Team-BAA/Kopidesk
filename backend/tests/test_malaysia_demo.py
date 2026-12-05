import asyncio
import socket
from shutil import copyfile
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from backend import load_malaysia_demo as demo
from backend.code_checks import apply_code_checks
from backend.load_sample import load_sample
from backend.main import app
from backend.storage import BriefStore


def test_offline_install_preserves_existing_desks_and_proves_every_claim(tmp_path, monkeypatch):
    path = tmp_path / "working.sqlite3"
    monkeypatch.setenv("KOPIDESK_DB", str(path))
    store = BriefStore(path)
    original = load_sample(store)
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args: pytest.fail("Offline install attempted DNS"))
    checked = asyncio.run(demo.prepare(store))
    assert checked == asyncio.run(demo.prepare(store))
    assert original == store.current_brief(original.desk_id)

    assert checked.funnel.articles == 6 and checked.funnel.sources == 5 and len(checked.stories) == 3
    with TestClient(app) as client:
        assert client.get(f"/desks/{checked.desk_id}/brief", params={"brief_id": checked.id}).json()["id"] == checked.id
        for story in checked.stories:
            articles = {a.id: a for a in story.articles}
            assert len({a.source_id for a in articles.values()}) == 2
            assert all(a.read_depth == "full_text" for a in articles.values())
            assert story.checked_claim_count == len(story.claims) == 2
            assert client.get(f"/desks/{checked.desk_id}/stories/{story.id}", params={"brief_id": checked.id}).status_code == 200
            for claim in story.claims:
                assert {e.article_id for e in claim.evidence} == articles.keys()
                for e in claim.evidence:
                    assert e.sentence_numbers and e.verdict == "supported"
                    assert apply_code_checks(claim.text, articles[e.article_id], e) == e


def test_live_preparation_fails_closed_and_can_resume_after_speech_failure(tmp_path, monkeypatch):
    store = BriefStore(tmp_path / "working.sqlite3")
    fallback = asyncio.run(demo.prepare(store))
    results = [[c.evidence for c in story.claims] for story in fallback.stories]
    first = [list(row) for row in results[0]]
    first[0][1] = first[0][1].model_copy(update={"verdict": "not_in_source"})
    checker = AsyncMock(side_effect=[first, *results])
    speech = AsyncMock(side_effect=[RuntimeError("Offline speech fixture"), None])
    monkeypatch.setattr(demo.claim_checker, "check_story", checker)
    monkeypatch.setattr(demo.anchor_audio, "generate_audio", speech)
    with pytest.raises(ValueError, match="full agreement"):
        asyncio.run(demo.prepare(store, live=True))
    assert asyncio.run(demo.prepare(store)) == fallback
    speech.assert_not_called()

    with pytest.raises(RuntimeError, match="Offline speech fixture"):
        asyncio.run(demo.prepare(store, live=True))
    verified = asyncio.run(demo.prepare(store, live=True))
    assert verified.id.endswith("-checked") and verified == asyncio.run(demo.prepare(store))
    assert store.load_brief(fallback.desk_id, fallback.id) == fallback
    assert checker.await_count == 4 and speech.await_count == 2


def test_portable_database_matches_the_reviewable_edition(tmp_path):
    path = tmp_path / "stage.sqlite3"
    copyfile(demo.PACK.with_suffix(".sqlite3"), path)
    store = BriefStore(path)
    desk, edition = demo.read_pack()
    assert [d.id for d in store.desks_with_briefs()] == [desk.id]
    assert store.load_desk(desk.id) == desk
    assert store.current_brief(desk.id) == edition
