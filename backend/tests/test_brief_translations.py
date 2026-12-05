import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, Mock

import pytest
from fastapi.testclient import TestClient

from backend import brief_translations as translations
from backend.load_sample import load_sample
from backend.main import app
from backend.models import claim_strength
from backend.storage import BriefStore
from backend.tests.test_anchor_audio import wav_clip


@pytest.fixture
def edition(tmp_path, monkeypatch):
    path = tmp_path / "desk.sqlite3"
    monkeypatch.setenv("KOPIDESK_DB", str(path))
    store = BriefStore(path)
    source = load_sample(store)

    def translate(agent, payload, **kwargs):
        assert agent.model == "gpt-6.1-terra" and kwargs["max_turns"] == 1
        rows = [{"item": item["item"], "text": "譯 · " + item["english"]} for item in json.loads(payload)]
        reply = Mock()
        reply.final_output_as.return_value = translations.RenderedLines(rows=rows)
        return reply

    writer = AsyncMock(side_effect=translate)
    speech = AsyncMock(return_value=(wav_clip().content, 0.005))
    monkeypatch.setattr(translations.Runner, "run", writer)
    monkeypatch.setattr(translations.anchor_audio, "synthesize", speech)
    return store, source, f"/desks/{source.desk_id}/briefs/{source.id}/translations/", writer, speech


@pytest.mark.parametrize("locale", translations.LANGUAGES)
def test_request_save_read_and_play_one_language(edition, locale):
    store, original, endpoint, writer, speech = edition
    with TestClient(app) as client:
        assert client.get(endpoint + locale).status_code == 404
        writer.assert_not_called()
        response = client.post(endpoint + locale)
        assert response.status_code == 200, response.text
        shown = response.json()
        for source, view in zip(original.stories, shown["stories"], strict=True):
            assert view["headline"]["text"] == "譯 · " + source.headline.text
            assert view["headline"]["claim_ids"] == source.headline.claim_ids
            assert view["label"] == source.label and view["checked_claim_count"] == source.checked_claim_count
            assert view["articles"] == [a.model_dump(mode="json") for a in source.articles]
            for claim, shown_claim in zip(source.claims, view["claims"], strict=True):
                assert claim.model_dump(mode="json", exclude={"text"}) == {k: v for k, v in shown_claim.items() if k != "text"}
        assert shown["coverage_footer"] == "譯 · " + original.coverage_footer
        assert len(shown["audio"]) == 1 and client.get(shown["audio"]["anchor"]["file"]).content.startswith(b"RIFF")
        (segments,), kwargs = speech.await_args
        assert segments[0].text == translations.LANGUAGES[locale].notice
        assert kwargs["language_direction"] == translations.LANGUAGES[locale].speech
        assert shown["stories"][0]["headline"]["text"].strip(".") in " ".join(s.text for s in segments)
        writer.reset_mock()
        assert client.get(endpoint + locale).json() == client.post(endpoint + locale).json() == shown
        writer.assert_not_awaited()
        speech.assert_awaited_once()
    assert store.current_brief(original.desk_id) == original


def test_wrong_number_or_dropped_line_is_not_published(edition):
    _, _, endpoint, writer, speech = edition
    def invalid(agent, payload, **kwargs):
        reply = Mock()
        reply.final_output_as.return_value = translations.RenderedLines(rows=[
            {"item": line["item"], "text": "译文 9999"} for line in json.loads(payload)
        ])
        return reply
    writer.side_effect = invalid
    with TestClient(app) as client:
        assert client.post(endpoint + "cmn-Hans").status_code == 503
        assert client.get(endpoint + "cmn-Hans").status_code == 404
        assert client.post(endpoint + "fr").status_code == 422
    speech.assert_not_called()


def test_audio_retry_and_edited_source(edition):
    store, brief, endpoint, writer, speech = edition
    speech.side_effect = ConnectionError("fixture speech outage")
    with TestClient(app) as client:
        partial = client.post(endpoint + "ms").json()
        assert partial["audio"] == {}
        assert client.get(endpoint + "ms").json() == partial
        assert client.get(endpoint + "yue-Hant").status_code == 404
        writer.reset_mock()
        speech.side_effect = None
        recovered = client.post(endpoint + "ms").json()
        assert "anchor" in recovered["audio"]
        writer.assert_not_awaited()
        brief.stories[0].why_it_matters["executive"] = "Updated meeting advice."
        store.save_brief(brief)
        assert client.get(endpoint + "ms").status_code == 404
        for check in brief.stories[0].claims[0].evidence:
            check.verdict = "not_in_source"
        # Mark the story's claims unchecked consistently with the stored-brief contract.
        story = brief.stories[0]
        strengths = [claim_strength(c, {a.id: a for a in story.articles}) for c in story.claims]
        story.checked_claim_count = sum(verified for _, verified in strengths)
        story.label = "unconfirmed"
        store.save_brief(brief)
        assert client.post(endpoint + "ms").status_code == 409
        writer.assert_not_called()


def test_preserve_amount_unit_and_date_as_a_single_expression():
    text = "Spend RM2.5 billion on 40 MW by 5 December 2026."
    masked, values = translations.protect_figures(text)
    assert masked == "Spend ⟦Q0⟧ on ⟦Q1⟧ by ⟦Q2⟧."
    assert values == ["RM2.5 billion", "40 MW", "5 December 2026"]


@pytest.mark.parametrize("locale", translations.LANGUAGES)
def test_target_language_direction_is_sent_to_speech(locale, monkeypatch):
    settings = translations.LANGUAGES[locale]
    speech = AsyncMock(return_value=wav_clip())
    client = MagicMock()
    client.__aenter__.return_value.audio.speech.create = speech
    monkeypatch.setattr(translations.anchor_audio, "AsyncOpenAI", lambda: client)
    asyncio.run(translations.anchor_audio.synthesize(
        [translations.anchor_audio.Segment(text=settings.notice)], language_direction=settings.speech,
    ))
    assert speech.await_args.kwargs["input"] == settings.notice
    assert settings.speech in speech.await_args.kwargs["instructions"]
    assert speech.await_args.kwargs["model"] == "gpt-4o-mini-tts"
