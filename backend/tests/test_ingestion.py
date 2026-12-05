from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from backend import daily_run, ingestion, selection, source_fetch
from backend.code_checks import apply_code_checks
from backend.models import Claim, Desk, DeskSource, Evidence, claim_strength
from backend.source_fetch import SourceUnavailable
from backend.storage import BriefStore


FIXTURES = Path(__file__).parent / "fixtures"
RUN_AT = datetime.fromisoformat("2026-12-05T00:15:00+08:00")


def mock_complete_responses(monkeypatch, read):
    def resource(url, *, fresh=False):
        return source_fetch.PublicResource(url, {}, read(url, fresh=fresh))

    monkeypatch.setattr(source_fetch, "read_public_resource", resource)


@pytest.fixture
def source():
    return DeskSource(id="press", name="Press", language="ms", source_type="trade",
                      url="https://press.test", feed_address="https://press.test/rss")


@pytest.mark.parametrize("retry_status,expected_depth,expected_last_sentence", [
    pytest.param(200, "full_text", "Pengendali menjangka pembinaan fasa kedua akan bermula tahun depan.",
                 id="complete-retry"),
    pytest.param(206, "summary_only", "容量为20兆瓦！", id="partial-retry"),
])
def test_partial_article_retries_before_assigning_read_depth(
        source, monkeypatch, tmp_path, retry_status, expected_depth, expected_last_sentence):
    html = (FIXTURES / "ingestion.html").read_bytes()
    partial = html.split(b"<p>Pengendali")[0]
    article_url = "https://press.test/hall"

    def read(url, *, fresh=False):
        if url == str(source.feed_address):
            return source_fetch.PublicResource(url, {}, (FIXTURES / "ingestion.xml").read_bytes())
        assert url == article_url
        status = retry_status if fresh else 206
        return source_fetch.PublicResource(url, {}, html if status == 200 else partial, status)

    monkeypatch.setattr(source_fetch, "read_public_resource", read)
    result = ingestion.fetch_source(source, RUN_AT, since=RUN_AT - timedelta(hours=2))
    store = BriefStore(tmp_path / "desk.db")
    desk = Desk(id="test", name="Test", industry="Data centres", company_lens="Operator",
                regions=[], languages=["ms"], roles=["sales"], sources=[source], watchlist=[],
                signals=[], exclusions=[], pinned_thread_ids=[])
    store.save_desk(desk)
    store.save_ingestion_run(ingestion.IngestionRun(id="run", desk_id=desk.id, run_at=RUN_AT, sources=[result]))
    saved, = store.load_ingestion_run("run").sources
    attempts = [f for f in saved.fetches if f.url == article_url]
    assert [f.attempt for f in attempts] == [1, 2]
    assert "206" in attempts[0].error
    assert bool(attempts[1].error) == (retry_status == 206)
    item, = saved.articles
    article = item.article
    assert article.read_depth == expected_depth
    sentence = article.sentences[-1]
    assert sentence.text == expected_last_sentence
    raw = Evidence(article_id=article.id, verdict="supported", sentence_numbers=[sentence.number])
    evidence = apply_code_checks(sentence.text, article, raw)
    assert evidence.quote_check_passed and evidence.number_check_passed
    claim = Claim(id="claim", text=sentence.text, evidence=[evidence])
    _, checked = claim_strength(claim, {article.id: article})
    assert checked == (expected_depth == "full_text")


def test_extracts_recent_items_and_records_fallback(source, monkeypatch):
    def read(url, *, fresh=False):
        if url == "https://press.test/hall":
            raise SourceUnavailable("Source returned HTTP 503.")
        fixture = {"https://press.test/rss": "ingestion.xml",
                   "https://press.test/campus": "ingestion.html"}[url]
        return (FIXTURES / fixture).read_bytes()

    mock_complete_responses(monkeypatch, read)
    result = ingestion.fetch_source(source, RUN_AT)
    assert len(result.articles) == 2
    assert result.fetches[0].extractor is None
    assert all(f.extractor == "trafilatura" for f in result.fetches[1:])
    full, summary = [item.article for item in result.articles]
    assert result.articles[0].title == "Campus di Johor"
    assert result.articles[0].published_at.isoformat() == "2026-12-03T00:15:00+08:00"
    assert full.read_depth == "full_text"
    assert [(s.number, s.text) for s in full.sentences] == [
        (1, "Syarikat itu membuka pusat data baharu di Johor."),
        (2, "Pelaburan fasa pertama berjumlah RM1.5 bilion."),
        (3, "Pengendali menjangka pembinaan fasa kedua akan bermula tahun depan."),
    ]
    assert summary.read_depth == "summary_only"
    assert [(s.number, s.text) for s in summary.sentences] == [
        (1, "机房已启用。"), (2, "容量为20兆瓦！"),
    ]
    assert [(f.url, f.error) for f in result.fetches] == [
        ("https://press.test/rss", None), ("https://press.test/campus", None),
        ("https://press.test/hall", "Source returned HTTP 503."),
        ("https://press.test/hall", "Source returned HTTP 503."),
    ]


def test_daily_command_persists_snapshots_and_requires_approval(source, monkeypatch, tmp_path):
    path = tmp_path / "desk.sqlite3"
    monkeypatch.setenv("KOPIDESK_DB", str(path))
    monkeypatch.setattr(daily_run, "malaysia_now", lambda: RUN_AT)
    store = BriefStore(path)
    desk = Desk(id="test", name="Test", industry="Data centres", company_lens="Operator",
                regions=[], languages=["ms"], roles=["sales"], sources=[source], watchlist=[],
                signals=[], exclusions=[], pinned_thread_ids=[])
    store.save_desk(desk)
    responses = {
        "https://press.test/rss": (FIXTURES / "ingestion.xml").read_bytes(),
        "https://press.test/campus": (FIXTURES / "ingestion.html").read_bytes(),
        "https://press.test/hall": b"<html><body></body></html>",
    }
    calls = []

    def read(url, *, fresh=False):
        calls.append(url)
        return responses[url]

    mock_complete_responses(monkeypatch, read)
    with pytest.raises(SystemExit, match="approved"):
        daily_run.main(["test"])
    assert calls == []
    desk.status = "approved"
    store.save_desk(desk)
    reply = Mock()
    reply.final_output_as.return_value = selection.Assessment(score=4, reason="Outside the watchlist.")
    model = AsyncMock(return_value=reply)
    monkeypatch.setattr(selection.Runner, "run", model)
    monkeypatch.setattr(daily_run.web_search, "search_news", AsyncMock(return_value=[]))
    first_id = daily_run.main(["test"])
    selected = BriefStore(path).load_article_selection(first_id)
    assert selected.funnel.articles == len(selected.left_out) == 2
    assert selected.stories == []
    original = BriefStore(path).load_ingestion_run(first_id)
    assert original.desk_id == desk.id
    assert original.run_at == RUN_AT
    assert original.sources[0].articles[1].article.read_depth == "summary_only"
    assert original.sources[0].fetches[-1].error
    responses["https://press.test/campus"] = responses["https://press.test/campus"].replace(
        b"RM1.5", b"RM2.4"
    )
    revised = store.load_ingestion_run(daily_run.main(["test"]))
    previous_article = original.sources[0].articles[0].article
    revised_article = revised.sources[0].articles[0].article
    assert previous_article.id != revised_article.id
    assert "RM1.5" in previous_article.sentences[1].text
    assert "RM2.4" in revised_article.sentences[1].text
    responses["https://press.test/rss"] = b"<html>Service unavailable</html>"
    second_id = daily_run.main(["test"])
    second = store.load_ingestion_run(second_id)
    assert store.load_article_selection(second_id).funnel.articles == 0
    assert model.await_count == 4  # two articles in each nonempty run
    assert second_id != first_id
    assert second.sources[0].fetches[0].error and not second.sources[0].articles
    assert store.load_ingestion_run(first_id) == original
    brief = store.current_brief(desk.id)
    assert brief.id == second_id and brief.quiet_day
    assert brief.stories == brief.talking_points == []
    assert brief.source_health[0].status == "down"


def test_seven_day_feed_window(source, monkeypatch):
    start = RUN_AT - timedelta(days=7)
    feed = (FIXTURES / "ingestion.xml").read_bytes().replace(
        b"Thu, 03 Dec 2026", b"Sat, 28 Nov 2026"
    ).replace(b"Wed, 02 Dec 2026 16:14:59 GMT", b"Fri, 27 Nov 2026 16:14:59 GMT")
    article = (FIXTURES / "ingestion.html").read_bytes()
    mock_complete_responses(monkeypatch, lambda url, **kw: feed if url.endswith("/rss") else article)
    result = ingestion.fetch_source(source, RUN_AT, start)
    assert [item.published_at for item in result.articles] == [start, RUN_AT - timedelta(minutes=75)]


def test_feed_failure_is_recorded(source, monkeypatch):
    def read(url, *, fresh=False):
        raise SourceUnavailable("Access denied by robots.txt.")

    monkeypatch.setattr(ingestion, "read_public", read)
    result = ingestion.fetch_source(source, RUN_AT)
    assert result.articles == []
    assert [(f.url, f.error) for f in result.fetches] == [
        ("https://press.test/rss", "Access denied by robots.txt."),
        ("https://press.test/rss", "Access denied by robots.txt."),
    ]


def test_empty_atom_feed_counts_as_a_successful_fetch(source, monkeypatch):
    feed = b'<feed xmlns="http://www.w3.org/2005/Atom"><title>Desk news</title></feed>'
    monkeypatch.setattr(ingestion, "read_public", lambda url, **kwargs: feed)
    result = ingestion.fetch_source(source, RUN_AT)
    assert result.articles == []
    assert [(f.url, f.error) for f in result.fetches] == [("https://press.test/rss", None)]


def test_named_js_source_keeps_rendered_evidence_or_only_its_summary(source, monkeypatch, tmp_path):
    from backend import source_health
    import asyncio

    source.article_extractor = "crawl4ai"
    def read(url, **kwargs):
        assert url == str(source.feed_address)
        return (FIXTURES / "ingestion.xml").read_bytes()
    calls = []
    def render(url, *, fresh):
        calls.append((url, fresh))
        if url.endswith("/hall"):
            raise SourceUnavailable("No rendered article text.")
        return "The new campus opened. Capacity is 20 MW."
    monkeypatch.setattr(ingestion, "read_public", read)
    monkeypatch.setattr(ingestion, "rendered_article_text", render)
    result = ingestion.fetch_source(source, RUN_AT)
    full, summary = [item.article for item in result.articles]
    assert full.read_depth == "full_text"
    assert [(s.number, s.text) for s in full.sentences] == [(1, "The new campus opened."), (2, "Capacity is 20 MW.")]
    assert summary.read_depth == "summary_only" and summary.sentences[0].text == "机房已启用。"
    assert [fresh for _, fresh in calls] == [False, False, True]
    desk = Desk(id="demo", name="Demo", industry="Data centres", company_lens="Operator",
                regions=[], roles=["sales"], languages=["ms"], sources=[source], watchlist=[],
                signals=[], exclusions=[], pinned_thread_ids=[], status="approved")
    run = ingestion.IngestionRun(id="run", desk_id=desk.id, run_at=RUN_AT, sources=[result])
    monkeypatch.setattr(source_health.web_search, "search_news", AsyncMock(return_value=[]))
    asyncio.run(source_health.record_health(desk, run))
    store = BriefStore(tmp_path / "db")
    store.save_desk(desk)
    store.save_ingestion_run(run)
    health, = store.load_ingestion_run(run.id).source_health
    assert (health.extractor, health.status, health.fallback) == ("crawl4ai", "degraded", "summary_only")
