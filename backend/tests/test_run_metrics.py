import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from agents import Usage

from backend import daily_run, run_metrics
from backend.brief_translations import edition_key
from backend.load_sample import load_sample
from backend.storage import BriefStore


def test_response_usage_and_real_speech_duration_stay_with_their_run():
    agent = SimpleNamespace(model="gpt-6.2-sol")
    response = SimpleNamespace(usage=Usage(requests=1, input_tokens=1000, output_tokens=200),
                               output=[SimpleNamespace(type="web_search_call")], raw_usage=None)
    response.usage.input_tokens_details.cached_tokens = 200

    async def collect():
        with run_metrics.measure() as outer:
            await run_metrics.hooks.on_llm_start(None, agent, None, [])
            await run_metrics.hooks.on_llm_end(None, agent, response)
            with run_metrics.measure() as inner:
                await run_metrics.hooks.on_llm_start(None, agent, None, [])
                assert inner.snapshot(False).partial
            run_metrics.speech_started()
            run_metrics.speech_received(60)
            return outer.snapshot(True)

    result = asyncio.run(collect())
    assert (result.input_tokens, result.cached_input_tokens, result.output_tokens) == (1000, 200, 200)
    assert (result.web_search_calls, result.audio_seconds, result.partial) == (1, 60, False)
    assert result.estimated_usd == pytest.approx(.0016 + .00002 + .002 + .01 + .015)


def test_failed_run_retains_elapsed_time_and_usage_without_publishing(tmp_path, monkeypatch):
    store = BriefStore(tmp_path / "run.db")
    sample = load_sample(store)
    desk = store.load_desk(sample.desk_id)
    desk.status = "approved"
    store.save_desk(desk)
    monkeypatch.setattr(daily_run, "uuid4", lambda: "failed-run")
    monkeypatch.setattr(daily_run.ingestion, "fetch_source", Mock(side_effect=ValueError("Offline fixture")))
    with pytest.raises(ValueError, match="Offline fixture"):
        daily_run.run_daily(store, desk.id, sample.run_at)
    metrics = store.load_ingestion_run("failed-run").run_metrics
    assert not metrics.completed and metrics.elapsed_seconds >= 0 and metrics.estimated_usd == 0
    assert store.current_brief(desk.id) == sample


def test_metrics_preserve_legacy_audio_and_translation_identity(tmp_path):
    store = BriefStore(tmp_path / "legacy.db")
    brief = load_sample(store)
    assert brief.run_metrics is None
    original_key = edition_key(brief, "ms")
    with run_metrics.measure() as meter:
        brief.run_metrics = meter.snapshot(True)
    assert edition_key(brief, "ms") == original_key
    # A footer update must not make an existing saved brief stale for the audio player.
    store.attach_audio(brief, "anchor")
