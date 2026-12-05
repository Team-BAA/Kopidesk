import asyncio
import hashlib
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


def wav_clip(frames=40, rate=8000, sample=b"\x42\x00"):
    buffer = BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        out.writeframes(sample * frames)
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

    def respond(agent, data):
        ids = {story["id"] for story in json.loads(data)}
        reply = Mock()
        reply.final_output_as.return_value = anchor.AnchorPlan(
            stories=[cue for cue in plan.stories if cue.story_id in ids]
        )
        return reply

    run = AsyncMock(side_effect=respond)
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
    legacy = brief.model_dump(mode="json", exclude={"audio", "quote_glosses"})
    for story in legacy["stories"]:
        del story["timeline_event_count"]
        for claim in story["claims"]:
            del claim["label"]
    for row in legacy["source_health"]:
        del row["extractor"]
    del legacy["withheld_stories"]
    del legacy["run_metrics"]
    old_key = hashlib.sha256(json.dumps(legacy, sort_keys=True).encode()).hexdigest()
    assert audio.file == f"/desks/audio/{old_key}.wav"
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
    monkeypatch.setattr(daily_run.repair, "check_brief", AsyncMock(return_value=brief.model_copy(deep=True)))
    monkeypatch.setattr(daily_run, "uuid4", lambda: brief.id)
    run = daily_run.run_daily(store, desk.id, brief.run_at)
    assert speech.await_count > 0
    saved = store.load_brief(desk.id, brief.id)
    assert saved.run_metrics == run.run_metrics == store.load_ingestion_run(run.id).run_metrics
    assert saved.run_metrics.completed and not saved.run_metrics.partial
    assert saved.run_metrics.audio_seconds > 0 and saved.run_metrics.estimated_usd > 0
    recordings = store.load_brief(desk.id, brief.id).audio
    assert set(recordings) == {"anchor", "exec60", "podcast"}
    with TestClient(app) as client:
        for recording in recordings.values():
            assert set(client.get(recording.file.removesuffix(".wav") + "/voices").json()) == {"british", "american"}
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


def test_executive_recording_uses_top_three_checked_stories_and_separate_cache(setup):
    store, brief, _, run, speech = setup
    anchor_file = asyncio.run(anchor.generate_anchor(store, brief))
    speech.reset_mock()
    executive_file = asyncio.run(anchor.generate_audio(store, brief, "exec60"))
    assert executive_file.file != anchor_file.file
    stories = brief.stories[:3]
    _, payload = run.await_args.args
    assert [s["id"] for s in json.loads(payload)] == [s.id for s in stories]
    lines = [call.kwargs["input"] for call in speech.await_args_list]
    assert lines[0] == anchor.NOTICE
    # A campus identifier (JHB1) must not outrank an amount or a forecast.
    for line, story in zip(lines[1:], [stories[1], stories[2], stories[0]], strict=True):
        assert line.startswith(story.label.capitalize() + ". " + story.summary[0].text)
        assert "Next." not in line
    assert stories[1].disagreements[0].description in lines[1]
    assert len(" ".join(lines).split()) <= anchor.EXEC_WORD_TARGET
    assert all(call.kwargs["voice"] == "cedar" and call.kwargs["speed"] == 1.15
               for call in speech.await_args_list)
    stored = store.load_brief(brief.desk_id, brief.id)
    assert stored.audio == {"anchor": anchor_file, "exec60": executive_file}
    with TestClient(app) as client:
        for recording in stored.audio.values():
            assert client.get(recording.file).content.startswith(b"RIFF")
    speech.reset_mock()
    assert asyncio.run(anchor.generate_audio(store, stored, "exec60")) == executive_file
    speech.assert_not_awaited()


def test_short_executive_edition_retains_unconfirmed_label(setup):
    _, brief, *_ = setup
    brief.stories = [next(s for s in brief.stories if s.label == "unconfirmed")]
    lines = asyncio.run(anchor.anchor_script(brief, "exec60"))
    assert len(lines) == 2
    assert lines[0].text == anchor.NOTICE
    assert lines[1].text.startswith("Unconfirmed. ")
    assert brief.stories[0].summary[0].text in lines[1].text
    brief.stories = []
    assert asyncio.run(anchor.anchor_script(brief, "exec60"))[0].text.startswith(anchor.NOTICE)


@pytest.mark.parametrize(("text", "expected"), [
    ("JHB1", False), ("DC12", False), ("123ABC", False),
    ("RM25.5 billion", True), ("150MW", True), ("945 TWh", True),
])
def test_executive_numeric_leads(text, expected):
    assert bool(anchor.FIGURE.search(text)) is expected


def test_long_quantified_summary_falls_back_to_a_complete_shorter_line(setup):
    _, brief, *_ = setup
    story = brief.stories[1]
    story.summary[0].text += " regional investment" * 90 + "."
    lines = asyncio.run(anchor.anchor_script(brief, "exec60"))
    assert lines[1].text.startswith(story.label.capitalize() + ". " + anchor.punctuate(story.headline.text))
    assert len(" ".join(line.text for line in lines).split()) <= anchor.EXEC_WORD_TARGET


def test_two_host_podcast_records_checked_dialogue_in_order(setup):
    store, brief, plan, runner, speech = setup
    plan.stories[0].transition = "Next."  # No banter before the first headline.
    audio_kinds = [asyncio.run(anchor.generate_audio(store, brief, preset)) for preset in ("anchor", "exec60")]
    speech.reset_mock()
    samples = {"marin": b"\x01\x00", "cedar": b"\x02\x00"}
    speech.side_effect = lambda **kwargs: wav_clip(sample=samples[kwargs["voice"]])
    podcast = asyncio.run(anchor.generate_audio(store, brief, "podcast"))
    calls = [call.kwargs for call in speech.await_args_list]
    assert calls[0]["voice"] == "marin" and calls[0]["input"] == anchor.PODCAST_NOTICE
    assert len(calls) == 1 + 2 * len(brief.stories)
    for i, story in enumerate(brief.stories):
        host, analyst = calls[1 + i * 2:3 + i * 2]
        transition = f"{plan.stories[i].transition} " if i and plan.stories[i].transition else ""
        assert host["input"].startswith(transition + story.label.capitalize() + ". " + story.headline.text)
        assert host["input"].endswith("?")
        assert (host["voice"], host["instructions"]) == ("marin", anchor.PODCAST_HOST)
        assert (analyst["voice"], analyst["instructions"]) == ("cedar", anchor.PODCAST_ANALYST)
        expected = [story.summary[j].text for j in plan.stories[i].summary_indices]
        expected.extend(item.description for item in story.disagreements)
        expected.extend(["Analysis.", story.why_it_matters["executive"]])
        assert analyst["input"] == " ".join(anchor.punctuate(line) for line in expected)
    assert len({audio.file for audio in [*audio_kinds, podcast]}) == 3
    with TestClient(app) as client:
        data = client.get(f"/desks/{brief.desk_id}/brief").json()
        assert data["audio"]["podcast"] == podcast.model_dump()
        with wave.open(BytesIO(client.get(podcast.file).content)) as stream:
            assert stream.readframes(stream.getnframes()) == b"".join(samples[c["voice"]] * 40 for c in calls)
    runner.reset_mock()
    speech.reset_mock()
    assert asyncio.run(anchor.generate_audio(BriefStore(store.path), brief, "podcast")) == podcast
    runner.assert_not_called()
    speech.assert_not_called()


def test_podcast_long_answer_keeps_the_analyst_voice(setup):
    _, brief, *_ = setup
    brief.stories = brief.stories[:1]
    sentence = "本地蓬勃發展" * 14 + "。"
    brief.stories[0].why_it_matters = {"finance": sentence * 25}
    notice, host, *answer = asyncio.run(anchor.anchor_script(brief, "podcast"))
    assert notice.speaker == host.speaker == "host" and "finance" in host.text
    assert len(answer) > 1
    assert all(s.speaker == "analyst" and len(s.text.encode()) <= anchor.MAX_TEXT_BYTES for s in answer)
    assert sentence * 25 in "".join(s.text.replace(" ", "") for s in answer)


def test_podcast_failure_keeps_existing_recording(setup):
    store, brief, _, _, speech = setup
    saved = asyncio.run(anchor.generate_anchor(store, brief))
    speech.side_effect = [wav_clip(), wav_clip(), ConnectionError("analyst unavailable")]
    with pytest.raises(ConnectionError, match="analyst unavailable"):
        asyncio.run(anchor.generate_audio(store, brief, "podcast"))
    assert store.load_brief(brief.desk_id, brief.id).audio == {"anchor": saved}


@pytest.mark.parametrize("preset", anchor.AUDIO_PRESETS)
def test_voice_choices_read_original_script_and_survive_restart(setup, preset):
    store, brief, _, planner, speech = setup
    original = asyncio.run(anchor.generate_audio(store, brief, preset))
    lines = [call.kwargs["input"] for call in speech.await_args_list]
    endpoint = original.file.removesuffix(".wav") + "/voices"
    with TestClient(app) as client:
        assert client.get(endpoint).json() == {}
        saved = {}
        for voice, accent, host, narrator in [("british", "British", "fable", "onyx"),
                                               ("american", "American", "nova", "coral")]:
            speech.reset_mock()
            audio = asyncio.run(anchor.generate_voice(store, original, preset, voice))
            calls = [call.kwargs for call in speech.await_args_list]
            assert [c["input"] for c in calls] == lines
            assert all(accent in c["instructions"] for c in calls)
            assert calls[0]["voice"] == (host if preset == "podcast" else narrator)
            assert {c["voice"] for c in calls} == ({host, narrator} if preset == "podcast" else {narrator})
            saved[voice] = audio.model_dump()
            assert client.get(audio.file).content.startswith(b"RIFF")
        assert client.get(endpoint).json() == saved
    speech.reset_mock()
    for voice in anchor.ENGLISH_VOICES:
        asyncio.run(anchor.generate_voice(BriefStore(store.path), original, preset, voice))
    speech.assert_not_awaited()
    planner.assert_awaited_once()
    assert len({original.file, *(a["file"] for a in saved.values())}) == 3


def test_failed_extra_voice_can_be_retried(setup):
    store, brief, _, _, speech = setup
    original = asyncio.run(anchor.generate_anchor(store, brief))
    speech.side_effect = [wav_clip(), ConnectionError("offline")]
    with pytest.raises(ConnectionError):
        asyncio.run(anchor.generate_voice(store, original, "anchor", "british"))
    with TestClient(app) as client:
        assert client.get(original.file.removesuffix(".wav") + "/voices").json() == {}
        assert client.get(original.file).status_code == 200
    speech.side_effect = None
    asyncio.run(anchor.generate_voice(store, original, "anchor", "british"))


def test_reloading_offline_sample_keeps_prepared_audio(setup):
    store, sample, _, planner, speech = setup
    recordings = {
        preset: asyncio.run(anchor.generate_audio(store, sample, preset))
        for preset in anchor.AUDIO_PRESETS
    }
    planner.reset_mock()
    speech.reset_mock()
    with TestClient(app) as client:
        clips = {preset: client.get(audio.file).content for preset, audio in recordings.items()}
        other = sample.model_copy(update={"id": "active-outage", "kind": "outage_test"})
        store.save_brief(other)
        store.select_demo_brief(sample.desk_id, other.kind, other.id)
        desk = store.load_desk(sample.desk_id)
        store.save_desk(desk.model_copy(update={"status": "approved"}))

        reloaded = load_sample(BriefStore(store.path))
        assert reloaded.audio == recordings
        assert store.current_brief(sample.desk_id).id == other.id
        assert store.load_desk(sample.desk_id).status == "approved"
        saved = client.get(f"/desks/{sample.desk_id}/brief", params={"brief_id": sample.id}).json()
        for preset, audio in recordings.items():
            assert saved["audio"][preset] == audio.model_dump()
            served = client.get(audio.file)
            assert served.status_code == 200 and served.headers["content-type"] == "audio/wav"
            assert served.content.startswith(b"RIFF") and served.content == clips[preset]
    planner.assert_not_awaited()
    speech.assert_not_awaited()
