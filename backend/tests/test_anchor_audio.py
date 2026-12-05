import asyncio
import json
import wave
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, Mock

import pytest
from agents import AgentOutputSchema
from fastapi.testclient import TestClient

from backend import anchor_audio as anchor
from backend import daily_run
from backend.load_sample import load_sample
from backend.main import app
from backend.models import AudioFile
from backend.storage import BriefStore


def wav_clip(frames=40, rate=8000):
    buffer = BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        out.writeframes(b"\x42\x00" * frames)
    return SimpleNamespace(content=buffer.getvalue())


@pytest.fixture
def setup(monkeypatch, tmp_path):
    path = tmp_path / "briefs.sqlite3"
    monkeypatch.setenv("KOPIDESK_DB", str(path))
    store = BriefStore(path)
    brief = load_sample(store)
    plan = anchor.AnchorPlan.model_validate_json(
        (Path(__file__).parent / "fixtures" / "anchor_plan.json").read_text()
    )
    reply = Mock()
    reply.final_output_as.return_value = plan
    run = AsyncMock(return_value=reply)
    monkeypatch.setattr(anchor.Runner, "run", run)
    speech = AsyncMock(return_value=wav_clip())
    client = MagicMock()
    client.__aenter__.return_value.audio.speech.create = speech
    monkeypatch.setattr(anchor, "AsyncOpenAI", lambda: client)
    return store, brief, plan, run, speech


def test_record_save_serve_and_reuse(setup):
    store, brief, _, run, speech = setup
    audio = asyncio.run(anchor.generate_anchor(store, brief))
    agent, payload = run.await_args.args
    assert agent.model == "gpt-6.1-terra"
    assert AgentOutputSchema(agent.output_type).json_schema()["additionalProperties"] is False
    assert "draft" not in json.loads(payload)[0]
    inputs = [call.kwargs["input"] for call in speech.await_args_list]
    assert inputs[0] == anchor.NOTICE
    for story, segment in zip(brief.stories, inputs[1:], strict=True):
        assert story.label.capitalize() + ". " + story.headline.text in segment
        assert story.summary[0].text in segment
        assert segment.endswith(story.why_it_matters["executive"])
    assert all(call.kwargs["voice"] == "cedar" and call.kwargs["model"] == "gpt-4o-mini-tts"
               for call in speech.await_args_list)
    assert audio.duration_seconds == len(inputs) * 40 / 8000
    saved = BriefStore(store.path).load_brief(brief.desk_id, brief.id)
    assert saved.audio["anchor"] == audio
    with TestClient(app) as client:
        response = client.get(audio.file)
        assert response.status_code == 200 and response.headers["content-type"] == "audio/wav"
        with wave.open(BytesIO(response.content)) as stream:
            assert stream.readframes(stream.getnframes()) == b"\x42\x00" * 40 * len(inputs)
        assert client.get("/desks/audio/missing.wav").status_code == 404
    assert asyncio.run(anchor.generate_anchor(store, saved)) == audio
    run.assert_awaited_once()
    assert speech.await_count == len(inputs)


@pytest.mark.parametrize("failure", ["missing story", "wrong index", "unchecked", "incompatible", "truncated WAV", "speech outage"])
def test_failure_never_publishes_partial_audio(setup, failure):
    store, brief, plan, run, speech = setup
    if failure == "missing story":
        plan.stories.pop()
    elif failure == "wrong index":
        plan.stories[0].summary_indices = [-1]
    elif failure == "unchecked":
        brief.stories[-1].claims[0].evidence[0].verdict = "not_in_source"
        store.save_brief(brief)
    elif failure == "incompatible":
        speech.side_effect = [wav_clip(), wav_clip(rate=16000)]
    elif failure == "truncated WAV":
        speech.side_effect = [wav_clip(), SimpleNamespace(content=wav_clip().content[:-4])]
    else:
        speech.side_effect = [wav_clip(), ConnectionError("speech unavailable")]
    with pytest.raises((ValueError, ConnectionError)):
        asyncio.run(anchor.generate_anchor(store, brief))
    if failure in ("wrong index", "missing story", "unchecked"):
        speech.assert_not_awaited()
    assert not store.load_brief(brief.desk_id, brief.id).audio


def test_snapshot_race_and_preserving_other_presets(setup):
    store, brief, *_ = setup
    updated = brief.model_copy(deep=True)
    updated.audio["exec60"] = AudioFile(file="old.wav", duration_seconds=57)
    store.save_brief(updated)
    asyncio.run(anchor.generate_anchor(store, brief))
    assert set(store.load_brief(brief.desk_id, brief.id).audio) == {"anchor", "exec60"}
    updated.stories[0].why_it_matters["executive"] = "Revised analysis."
    store.save_brief(updated)
    with pytest.raises(ValueError, match="changed"):
        asyncio.run(anchor.generate_anchor(store, brief))


def test_multilingual_speech_limits():
    sentence = "本地蓬勃發展" * 14 + "。"
    segments = anchor.split_for_speech(sentence * 30)
    assert len(segments) > 1
    assert "".join(seg.text.replace(" ", "") for seg in segments) == sentence * 30
    assert all(seg.text.endswith("。") and len(seg.text) < 4096
               and len((seg.text + anchor.DELIVERY).encode()) < 2000 for seg in segments)
    with pytest.raises(ValueError, match="sentence exceeds"):
        anchor.split_for_speech("a" * 4096 + ".")


def test_daily_audio_uses_only_exact_run_snapshot(setup, monkeypatch):
    store, brief, _, run_model, speech = setup
    desk = store.load_desk(brief.desk_id)
    desk.status = "approved"
    desk.sources, desk.watchlist = [], []
    store.save_desk(desk)
    monkeypatch.setattr(daily_run, "uuid4", lambda: "different-run")
    daily_run.run_daily(store, desk.id, brief.run_at)
    run_model.assert_not_called()
    assert not store.load_brief(desk.id, "different-run").audio
    # Replay a completed writer/checker snapshot at the point the daily run saves it.
    monkeypatch.setattr(daily_run.writer, "write_brief", AsyncMock(return_value=brief))
    monkeypatch.setattr(daily_run, "uuid4", lambda: brief.id)
    daily_run.run_daily(store, desk.id, brief.run_at)
    assert speech.await_count > 0 and store.load_brief(desk.id, brief.id).audio["anchor"]
    assert not store.load_brief(desk.id, "different-run").audio


def test_first_speech_failure_preserves_the_provider_error(setup):
    store, brief, _, _, speech = setup
    speech.side_effect = ConnectionError("provider unavailable")
    with pytest.raises(ConnectionError, match="provider unavailable"):
        asyncio.run(anchor.generate_anchor(store, brief))
    assert not store.load_brief(brief.desk_id, brief.id).audio


def test_role_specific_desk_uses_its_available_analysis(setup):
    _, brief, *_ = setup
    story = brief.stories[0]
    story.why_it_matters = {"finance": "Check the financing terms."}
    segments = asyncio.run(anchor.anchor_script(brief))
    assert segments[1].text.endswith("Why it matters for finance readers. Analysis. Check the financing terms.")
