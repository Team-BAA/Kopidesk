import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from backend import planted_error, quote_glosses
from backend.models import Brief, Desk
from backend.storage import BriefStore


@pytest.fixture
def edition(tmp_path):
    sample = json.loads((Path(__file__).parent / "fixtures/stored_run.json").read_text())
    store = BriefStore(tmp_path / "demo.sqlite3")
    store.save_desk(Desk.model_validate(sample["desk"]))
    brief = Brief.model_validate(sample["brief"])
    store.save_brief(brief)
    return store, brief


@pytest.mark.parametrize(("lang", "original"), [
    ("ms", "Kapasiti yang dirancang ialah 20 MW."),
    ("zh", "规划容量为20兆瓦。"),
])
def test_translate_only_cited_original_once_and_preserve_checked_edition(edition, monkeypatch, lang, original):
    store, brief = edition
    article = brief.stories[0].articles[0]
    article.language = lang
    article.sentences[1].text = original
    store.save_brief(brief)
    translation = "The planned capacity is 20 MW."
    reply = Mock()
    reply.final_output = quote_glosses.Translations(rows=[{"item": 1, "english": translation}])
    run = AsyncMock(return_value=reply)
    monkeypatch.setattr(quote_glosses.Runner, "run", run)

    for _ in range(2):
        assert asyncio.run(quote_glosses.enrich_stored(store, brief.desk_id, brief.id, brief.kind)) == 0
    run.assert_awaited_once()
    agent, payload = run.await_args.args
    assert agent.model == "gpt-6.1-terra"
    assert json.loads(payload) == [{"item": 1, "language": lang, "original": original}]
    saved = store.current_brief(brief.desk_id)
    assert saved.quote_glosses == {lang: {original: translation}}
    assert saved.model_dump(exclude={"quote_glosses"}) == brief.model_dump(exclude={"quote_glosses"})
    assert planted_error.snapshot_id(saved) == planted_error.snapshot_id(brief)


def test_invalid_response_leaves_original_available_for_retry(edition, monkeypatch):
    _, brief = edition
    reply = Mock()
    reply.final_output = quote_glosses.Translations(rows=[{"item": 2, "english": "Wrong item"}])
    monkeypatch.setattr(quote_glosses.Runner, "run", AsyncMock(return_value=reply))
    asyncio.run(quote_glosses.add_glosses(brief))
    assert brief.quote_glosses == {} and len(quote_glosses.missing_quotes(brief)) == 1


def test_concurrent_update_during_backfill_is_preserved(edition, monkeypatch):
    store, brief = edition

    async def changed_during_translation(snapshot):
        brief.coverage_footer = "Updated coverage"
        store.save_brief(brief)
        snapshot.quote_glosses = {"ms": {"Kapasiti yang dirancang ialah 20 MW.": "The planned capacity is 20 MW."}}

    monkeypatch.setattr(quote_glosses, "add_glosses", changed_during_translation)
    with pytest.raises(ValueError, match="changed during translation"):
        asyncio.run(quote_glosses.enrich_stored(store, brief.desk_id, brief.id, brief.kind))
    assert store.current_brief(brief.desk_id) == brief


def test_recheck_uses_original_even_when_stored_gloss_disagrees(edition, monkeypatch):
    from backend import claim_checker

    _, brief = edition
    story = brief.stories[0]
    article = story.articles[0]
    original = article.sentences[1].text
    brief.quote_glosses = {"ms": {original: "The planned capacity is 999 MW."}}
    reply = Mock()
    reply.final_output_as.return_value = claim_checker.SourceVerdicts(verdicts=[{
        "claim_number": 1, "verdict": "supported", "sentence_numbers": [2], "reason": "Source gives 20 MW.",
    }])
    run = AsyncMock(return_value=reply)
    monkeypatch.setattr(claim_checker.Runner, "run", run)
    published = story.draft.claims[0].model_copy(update={"text": story.claims[0].text})
    draft = story.draft.model_copy(update={"claims": [published]})
    checks = asyncio.run(claim_checker.check_story(draft, [article]))
    payload = json.loads(run.await_args.args[1])
    assert original in [s["text"] for s in payload["sentences"]]
    assert "999 MW" not in run.await_args.args[1]
    assert checks[0][0].verdict == "supported" and checks[0][0].quote_check_passed
