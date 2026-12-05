import asyncio
import json
from contextlib import contextmanager, nullcontext
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx2
import pytest
from agents import AgentOutputSchema, OpenAIProvider, RunConfig
from openai import AsyncOpenAI
from openai.types.responses import ResponseFunctionWebSearch

from backend import daily_run, ingestion, selection, web_search
from backend.models import Desk, DeskSource
from backend.storage import BriefStore


END = datetime.fromisoformat("2026-12-05T08:00:00+08:00")
START = END - timedelta(hours=24)


def hit(path, *, published_at=START.isoformat(), host="press.test"):
    return dict(url=f"https://{host}/{path}", published_at=published_at, title="Campus update",
                excerpt="新园区已启用。首期为20兆瓦。", outlet="Daily Press",
                language="zh", source_type="general")


def response(rows, urls, *, status="completed"):
    call = ResponseFunctionWebSearch(id="ws_1", type="web_search_call", status=status, action={
        "type": "search", "sources": [{"type": "url", "url": url} for url in urls]
    })
    return SimpleNamespace(raw_responses=[SimpleNamespace(output=[call])],
                           final_output=web_search.SearchResults(articles=rows))


@pytest.fixture
def desk():
    desk_source = DeskSource(id="press", name="Press", language="zh", source_type="trade",
                             url="https://press.test", feed_address="https://press.test/rss")
    return Desk(id="desk", name="Desk", industry="Data centres", company_lens="Operator",
                regions=["Johor"], roles=["sales"], languages=["zh"], sources=[desk_source],
                watchlist=["Campus", "Power", "Grid"], signals=[], exclusions=[], pinned_thread_ids=[],
                status="approved")


@pytest.mark.parametrize("window_start", [None, END - timedelta(days=7)])
def test_daily_gap_fill_with_recorded_searches(desk, tmp_path, monkeypatch, window_start):
    since = window_start or START
    store = BriefStore(tmp_path / "desk.sqlite3")
    store.save_desk(desk)
    feed_article = ingestion.IngestedArticle(title="From RSS", published_at=END, article={
        "id": "original", "source_id": "press", "outlet": "Press", "source_type": "trade",
        "language": "zh", "url": "https://press.test/news?id=1&utm_source=rss",
        "read_depth": "full_text", "sentences": [{"number": 1, "text": "原文。"}],
    })
    monkeypatch.setattr(ingestion, "fetch_source", lambda source, *_:
                        ingestion.SourceResult(source_id=source.id, articles=[feed_article]))
    rows = [hit("news?id=1#top"), hit("news?id=2", published_at=since.isoformat()),
            hit("uncited"), hit("undated", published_at=None),
            hit("stale", published_at=(since - timedelta(seconds=1)).isoformat()),
            hit("future", published_at=(END + timedelta(seconds=1)).isoformat()),
            hit("date-only", published_at="2026-12-05")]
    urls = [row["url"] for row in rows if row["url"] != "https://press.test/uncited"]
    outside = hit("power", host="new.test", published_at=END.isoformat())
    run = AsyncMock(side_effect=[
        response(rows, urls), response([], [], status="failed"),
        response([rows[1], outside], [rows[1]["url"], outside["url"]]),
    ])
    async def replay(agent, *args, **kwargs):
        if agent is selection.scorer:
            assessment = selection.Assessment(score=3, reason="Outside this desk's signals.")
            return SimpleNamespace(final_output_as=lambda *a, **kw: assessment)
        return await run(agent, *args, **kwargs)

    monkeypatch.setattr(web_search.Runner, "run", replay)
    monkeypatch.setattr(web_search, "trace", lambda *a, **kw: nullcontext())
    spans = []

    @contextmanager
    def span(name, data):
        spans.append(data["query"])
        yield

    monkeypatch.setattr(web_search, "custom_span", span)
    saved = store.load_ingestion_run(daily_run.run_daily(store, desk.id, END, window_start=window_start).id)
    assert store.load_article_selection(saved.id).funnel.articles == 3
    assert spans == desk.watchlist
    assert list(saved.search_errors) == ["Power"]
    brief = store.current_brief(desk.id)
    assert [s.source_id for s in brief.source_health] == ["press"]
    assert "Watchlist search unavailable for Power" in brief.coverage_footer
    for call, query in zip(run.await_args_list, desk.watchlist, strict=True):
        agent, raw = call.args
        payload = json.loads(raw)
        assert (payload["query"], payload["since"], payload["until"]) == (
            query, since.isoformat(), END.isoformat())
        assert call.kwargs["max_turns"] == 1
        assert agent.model == "gpt-6.2-sol"
        assert agent.tools[0].name == "web_search"
        assert agent.model_settings.tool_choice == "required"
        assert agent.model_settings.extra_args["max_tool_calls"] == 1
        assert AgentOutputSchema(agent.output_type).is_strict_json_schema()
    by_source = [s.articles for s in saved.sources]
    original, extra = by_source[0]
    assert original == feed_article
    assert (extra.article.source_id, extra.article.source_type, extra.article.outlet) == (
        "press", "trade", "Press")
    assert extra.article.read_depth == "web_search" and extra.published_at == since
    assert [(s.number, s.text) for s in extra.article.sentences] == [
        (1, "新园区已启用。"), (2, "首期为20兆瓦。")]
    assert str(extra.article.url) == "https://press.test/news?id=2"
    assert len(by_source) == 2 and len(by_source[1]) == 1
    assert by_source[1][0].article.read_depth == "web_search"
    assert by_source[1][0].published_at == END


@pytest.mark.parametrize("urls", [[], ["https://unrelated.test/"]])
def test_unattributed_hits_report_a_coverage_gap(desk, monkeypatch, urls):
    monkeypatch.setattr(web_search, "trace", lambda *a, **kw: nullcontext())
    monkeypatch.setattr(web_search, "custom_span", lambda *a, **kw: nullcontext())
    monkeypatch.setattr(web_search.Runner, "run", AsyncMock(return_value=response([hit("1")], urls)))
    with pytest.raises(web_search.SearchUnavailable, match="No article URL matched"):
        asyncio.run(web_search.search_news("Power", desk=desk, since=START, until=END))


def test_single_outlet_search_through_sdk(desk, monkeypatch):
    since = END - timedelta(days=30)
    rows = [hit("1", host="regional.press.test", published_at=since.isoformat()),
            hit("2", host="other.test")]
    search_call = response(rows, [r["url"] for r in rows]).raw_responses[0].output[0]
    requests = []

    def reply(request):
        requests.append(json.loads(request.content))
        return httpx2.Response(200, json={
            "id": "resp_offline", "object": "response", "status": "completed",
            "model": "gpt-6.2-sol", "created_at": 1796428800,
            "output": [search_call.model_dump(exclude_none=True), {
                "id": "msg_1", "type": "message", "role": "assistant", "status": "completed",
                "content": [{"type": "output_text", "text": json.dumps({"articles": rows}),
                             "annotations": []}],
            }],
        })

    async def replay():
        async with AsyncOpenAI(api_key="offline", http_client=httpx2.AsyncClient(
            transport=httpx2.MockTransport(reply)
        )) as client:
            original_run = web_search.Runner.run
            config = RunConfig(model_provider=OpenAIProvider(openai_client=client), tracing_disabled=True)

            async def run(*args, **kwargs):
                return await original_run(*args, **kwargs, run_config=config)

            monkeypatch.setattr(web_search.Runner, "run", run)
            monkeypatch.setattr(web_search, "trace", lambda *a, **kw: nullcontext())
            monkeypatch.setattr(web_search, "custom_span", lambda *a, **kw: nullcontext())
            return await web_search.search_news("Campus", desk=desk, since=since, until=END,
                                                domain="press.test")

    articles = asyncio.run(replay())
    assert [str(item.article.url) for item in articles] == [rows[0]["url"]]
    request, = requests
    assert request["max_tool_calls"] == 1
    assert request["model"] == "gpt-6.2-sol"
    assert request["tools"][0]["filters"]["allowed_domains"] == ["press.test"]
    assert "web_search_call.action.sources" in request["include"]
