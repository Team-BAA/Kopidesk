import asyncio
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, Mock

import pytest

from backend import history_backfill as history
from backend.ingestion import IngestedArticle, numbered_sentences
from backend.load_sample import load_sample
from backend.models import Article, PinnedStory
from backend.storage import BriefStore


END = datetime.fromisoformat("2026-12-05T12:00:00+08:00")


def test_backfill_uses_only_explicit_dates_and_resumes(tmp_path, monkeypatch):
    store = BriefStore(tmp_path / "desk.db")
    brief = load_sample(store)
    desk = store.load_desk(brief.desk_id)
    desk.status = "approved"
    desk.pinned_stories = [PinnedStory(id="pin1", note="First campus"),
                           PinnedStory(id="pin2", note="Second campus")]
    desk.pinned_thread_ids = [p.id for p in desk.pinned_stories]
    store.save_desk(desk)
    sentences = numbered_sentences("Campus opened on 8 November 2026. A second campus is planned.")
    article = Article(id="a", url="https://press.test/campus", source_id="press", outlet="Press",
                      language="en", source_type="trade", read_depth="web_search", sentences=sentences)
    item = IngestedArticle(title="Campus", article=article, published_at=END)
    proposals = [
        ("a", 1, "2026-11-08"), ("a", 1, "2026-11-08"), ("a", 2, "2026-12-05"),
        ("a", 1, "2026-11-01"), ("elsewhere", 1, "2026-11-08"), ("a", 3, "2026-11-08"),
    ]
    events = history.Candidates(events=[history.Candidate(article_id=aid, sentence_number=n, date=d)
                                        for aid, n, d in proposals])
    output = Mock()
    output.final_output_as.return_value = events
    model = AsyncMock(return_value=output)
    search = AsyncMock(side_effect=[[item], RuntimeError("temporarily unavailable"), []])
    monkeypatch.setattr(history.Runner, "run", model)
    monkeypatch.setattr(history.web_search, "search_news", search)
    with pytest.raises(RuntimeError, match="temporarily unavailable"):
        asyncio.run(history.backfill(store, desk.id, END))
    asyncio.run(history.backfill(BriefStore(store.path), desk.id, END))
    asyncio.run(history.backfill(store, desk.id, END + timedelta(days=1)))
    assert [call.args[0] for call in search.await_args_list] == ["First campus", "Second campus", "Second campus"]
    assert search.await_args_list[0].kwargs["since"] == END - timedelta(days=30)
    assert search.await_args_list[0].kwargs["until"] == END
    assert model.await_count == 1 and model.await_args.args[0].model == "gpt-6-luna"
    threads, _ = store.thread_history(desk.id, END)
    event, = threads["pin1"].events
    assert (event.date.isoformat(), event.text, event.source_url) == (
        "2026-11-08", sentences[0].text, article.url)
    assert threads["pin2"].events == []
    assert "pin1" not in store.thread_history(desk.id, END - timedelta(seconds=1))[0]
    assert store.latest_brief(desk.id) == brief


@pytest.mark.parametrize("sentence,expected", [
    ("Tapak dibuka pada 8 November 2026.", True),
    ("园区于2026年11月8日启用。", True),
    ("The campus opened on 8 November.", False),
    ("Work started on 2026-11-08 and ended on 2026-11-10.", False),
    ("The opening was 2026-10-08.", False),
])
def test_original_sentence_must_date_the_event(sentence, expected, monkeypatch):
    article = Article(id="a", url="https://press.test/campus", source_id="press", outlet="Press",
                      language="ms", source_type="trade", read_depth="web_search",
                      sentences=numbered_sentences(sentence))
    day = "2026-10-08" if "2026-10" in sentence else "2026-11-08"
    output = Mock()
    output.final_output_as.return_value = history.Candidates(events=[
        history.Candidate(article_id="a", sentence_number=1, date=day)])
    monkeypatch.setattr(history.Runner, "run", AsyncMock(return_value=output))
    thread = asyncio.run(history.extract_thread(
        PinnedStory(id="pin", note="Campus opening"),
        [IngestedArticle(title="Campus update", article=article, published_at=END)],
        (END - timedelta(days=30)).date(), END.date(),
    ))
    assert bool(thread.events) == expected
