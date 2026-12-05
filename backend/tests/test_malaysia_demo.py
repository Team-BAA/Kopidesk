import asyncio
import json
import socket
import sqlite3
import wave
from array import array
from io import BytesIO
from pathlib import Path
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
    legacy_desk, legacy = demo.read_pack(demo.LEGACY)
    store.seed_sample(legacy_desk, legacy)
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args: pytest.fail("Offline install attempted DNS"))
    checked = asyncio.run(demo.prepare(store))
    assert checked == asyncio.run(demo.prepare(store))
    assert original == store.current_brief(original.desk_id)

    assert store.current_brief(checked.desk_id) == checked
    assert store.load_desk(legacy_desk.id) == legacy_desk
    old = store.load_brief(legacy.desk_id, legacy.id)
    assert old.stories == legacy.stories and set(old.audio) == {"exec60"}
    articles = [a for story in checked.stories for a in story.articles]
    assert len(checked.stories) == len({s.id for s in checked.stories}) == 10
    assert len({str(a.url) for a in articles}) == checked.funnel.articles == 20
    assert len({a.source_id for a in articles}) == checked.funnel.sources == 11
    assert set(checked.audio) == {"anchor", "exec60", "podcast"}
    with TestClient(app) as client:
        assert client.get(f"/desks/{checked.desk_id}/brief", params={"brief_id": checked.id}).json()["id"] == checked.id
        for recording in [*checked.audio.values(), old.audio["exec60"]]:
            response = client.get(recording.file)
            assert response.headers["content-type"] == "audio/wav"
            with wave.open(BytesIO(response.content)) as wav:
                assert wav.getnframes() / wav.getframerate() == pytest.approx(recording.duration_seconds)
                assert wav.getsampwidth() == 2
                pcm = array("h", wav.readframes(wav.getframerate() * 5))
                assert max(pcm) - min(pcm) > 1000
            script = json.loads(store.recording_script(Path(recording.file).stem))
            assert "AI-generated" in script[0]["text"]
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


def test_offline_reload_repairs_missing_media_and_rejects_unrelated_narration(tmp_path):
    path = tmp_path / "stage.sqlite3"
    copyfile(demo.DATABASE, path)
    store = BriefStore(path)
    desk, edition = demo.read_pack()
    saved = store.load_brief(desk.id, edition.id)
    digest = Path(saved.audio["podcast"].file).stem
    with sqlite3.connect(path) as db:
        db.execute("DELETE FROM anchor_recordings WHERE snapshot_hash=?", (digest,))
    assert asyncio.run(demo.prepare(store)) == saved
    assert store.read_anchor_wav(digest).startswith(b"RIFF")

    saved.stories[0].why_it_matters["executive"] = "Which local team will verify this?"
    saved.audio = {}
    store.save_brief(saved)
    with pytest.raises(ValueError, match="differs from the bundled narration"):
        asyncio.run(demo.prepare(store))
    assert not store.load_brief(desk.id, saved.id).audio


def test_live_preparation_fails_closed_and_can_resume_after_speech_failure(tmp_path, monkeypatch):
    store = BriefStore(tmp_path / "working.sqlite3")
    fallback = asyncio.run(demo.prepare(store))
    results = [[c.evidence for c in story.claims] for story in fallback.stories]
    first = [list(row) for row in results[0]]
    first[0][1] = first[0][1].model_copy(update={"verdict": "not_in_source"})
    checker = AsyncMock(side_effect=[first, *results])
    async def record_checked(store, brief, preset):
        if speech.await_count == 1:
            raise RuntimeError("Offline speech fixture")
        return demo.install_audio(store, brief, fallback.id, (preset,)).audio[preset]

    speech = AsyncMock(side_effect=record_checked)
    monkeypatch.setattr(demo.claim_checker, "check_story", checker)
    monkeypatch.setattr(demo.anchor_audio, "generate_audio", speech)
    with pytest.raises(ValueError, match="full agreement"):
        asyncio.run(demo.prepare(store, live=True))
    assert asyncio.run(demo.prepare(store)) == fallback
    speech.assert_not_called()

    with pytest.raises(RuntimeError, match="Offline speech fixture"):
        asyncio.run(demo.prepare(store, live=True))
    assert asyncio.run(demo.prepare(store)) == fallback
    verified = asyncio.run(demo.prepare(store, live=True))
    assert verified.id.endswith("-checked") and verified == asyncio.run(demo.prepare(store))
    assert store.load_brief(fallback.desk_id, fallback.id) == fallback
    assert checker.await_count == len(fallback.stories) + 1 and speech.await_count == 2


def test_portable_database_matches_the_reviewable_edition(tmp_path):
    path = tmp_path / "stage.sqlite3"
    copyfile(demo.DATABASE, path)
    store = BriefStore(path)
    desk, edition = demo.read_pack()
    assert [d.id for d in store.desks_with_briefs()] == [desk.id]
    assert store.load_desk(desk.id) == desk
    bundled = store.current_brief(desk.id)
    assert bundled.model_dump(exclude={"audio"}) == edition.model_dump(exclude={"audio"})
    assert asyncio.run(demo.prepare(store)) == bundled
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("SELECT count(*) FROM anchor_recordings").fetchone() == (4,)
