from datetime import datetime
from unittest.mock import AsyncMock, Mock

import pytest

from backend import daily_run, ingestion, selection, web_search
from backend.models import Desk, DeskSource
from backend.source_fetch import SourceUnavailable
from backend.storage import BriefStore


END = datetime.fromisoformat("2026-12-05T12:00:00+08:00")
EMPTY = b'<feed xmlns="http://www.w3.org/2005/Atom"><title>Desk news</title></feed>'


@pytest.mark.parametrize("mode,status", [
    ("quiet", "ok"), ("retry", "ok"), ("search", "degraded"), ("empty", "down"),
    ("unavailable", "down"), ("duplicate", "degraded"),
])
def test_run_health_reloads_with_evidence(mode, status, tmp_path, monkeypatch):
    source = DeskSource(id="press", name="Press", language="en", source_type="trade",
                        url="https://press.test", feed_address="https://press.test/rss")
    desk = Desk(id="desk", name="Desk", industry="Data centres", company_lens="Operator",
                regions=[], languages=["en"], roles=["sales"], sources=[source], watchlist=[],
                signals=[], exclusions=[], pinned_thread_ids=[], status="approved")
    store = BriefStore(tmp_path / "desk.db")
    store.save_desk(desk)
    reads = []

    def read(url, *, fresh=False):
        reads.append(fresh)
        if mode == "quiet" or (mode == "retry" and fresh):
            return EMPTY
        raise SourceUnavailable("HTTP 503")

    monkeypatch.setattr(ingestion, "read_public", read)
    hit = web_search.SearchHit(url="https://press.test/news", title="Campus opens",
                               published_at=END.isoformat(), excerpt="The campus opened.",
                               outlet="Press", language="en", source_type="trade")
    item = web_search._search_article(hit, hit.url, desk, END, END)
    if mode == "duplicate":
        desk.watchlist = ["Campus"]
        store.save_desk(desk)
        async def fill(_, run):
            other = item.model_copy(update={"article": item.article.model_copy(
                update={"source_id": "web:regional.press.test"})})
            run.sources.append(ingestion.SourceResult(source_id=other.article.source_id,
                                                      articles=[other]))
        monkeypatch.setattr(web_search, "fill_gaps", fill)
    search = AsyncMock(return_value=[item] if mode in {"search", "duplicate"} else [])
    if mode == "unavailable":
        search.side_effect = web_search.SearchUnavailable("Search incomplete")
    monkeypatch.setattr(web_search, "search_news", search)
    reply = selection.Assessment(score=2, reason="Outside desk")
    model = Mock()
    model.final_output_as.return_value = reply
    monkeypatch.setattr(selection.Runner, "run", AsyncMock(return_value=model))
    result = daily_run.run_daily(store, desk.id, END)
    run = BriefStore(store.path).load_ingestion_run(result.id)
    row, = run.source_health
    brief = store.current_brief(desk.id)
    assert brief.source_health == run.source_health
    assert run.coverage_footer in brief.coverage_footer
    assert row.status == status and row.source_id == source.id
    assert row.track_record.failures == (0 if mode in {"quiet", "retry"} else 1)
    assert reads == ([False] if mode == "quiet" else [False, True])
    assert all(f.attempted_at for f in run.sources[0].fetches)
    assert row.last_fetch == run.sources[0].fetches[-1].attempted_at
    if mode in {"quiet", "retry"}:
        search.assert_not_awaited()
    else:
        assert run.sources[0].fetches[-1].kind == "outlet_search"
        assert search.await_args.kwargs["domain"] == "press.test"
        assert row.reason and "Press" in run.coverage_footer
    if mode == "search":
        assert run.sources[0].articles[0].article.read_depth == "web_search"
    if mode == "duplicate":
        assert sum(len(s.articles) for s in run.sources) == 1
        assert row.fallback == "web_search"
    if mode == "retry":
        assert row.fallback == "retry"
    if mode == "unavailable":
        assert "Search incomplete" in row.reason
