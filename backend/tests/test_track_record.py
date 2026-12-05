import json
from datetime import timedelta
from unittest.mock import AsyncMock, Mock

from pydantic import HttpUrl

from backend import daily_run, ingestion, selection, web_search, writer
from backend.load_sample import load_sample
from backend.models import Evidence
from backend.storage import BriefStore


def test_published_counts_require_support_and_deduplicate_versions(tmp_path):
    brief = load_sample(BriefStore(tmp_path / "desk.db"))
    story = brief.stories[0].model_copy(deep=True)
    article = story.articles[0]
    source_id = article.source_id
    row = next(s for s in brief.source_health if s.source_id == source_id)
    # Feed/search versions and repeated citations all refer to one article.
    alias = article.model_copy(update={"id": "alias", "read_depth": "web_search",
                                       "url": HttpUrl(str(article.url) + "#search")})
    story.articles.append(alias)
    claim = story.claims[0]
    good = Evidence(article_id=article.id, verdict="supported", sentence_numbers=[1],
                    quote_check_passed=True, number_check_passed=True)
    claim.evidence = [good, good.model_copy(update={"article_id": alias.id})]
    story.claims = [claim, claim.model_copy(update={"id": "repeat"})]
    items = [ingestion.IngestedArticle(article=a, title="Coverage", published_at=brief.run_at)
             for a in (article, alias)]
    run = ingestion.IngestionRun(id=brief.id, desk_id=brief.desk_id, run_at=brief.run_at,
                                 sources=[ingestion.SourceResult(source_id=source_id, articles=items)],
                                 source_health=[row])
    selected = selection.ArticleSelection(scores={}, left_out=[], stories=[[article.id, alias.id]],
                                          funnel=brief.funnel)

    def counts():
        health, _ = writer.coverage(run, selected, [story])
        record = health[0].track_record
        return record.fetched, record.kept, record.passed_checking, record.used

    assert counts() == (1, 1, 1, 1)
    good.verdict = "not_in_source"
    assert counts() == (1, 1, 0, 1)
    claim.evidence[1].number_check_passed = False
    assert counts() == (1, 1, 0, 0)


def test_completed_runs_drive_later_scoring_and_quiet_run_clears_flag(tmp_path, monkeypatch):
    store = BriefStore(tmp_path / "desk.db")
    sample = load_sample(store)
    article = sample.stories[0].articles[0]
    item = ingestion.IngestedArticle(article=article, title="Stored article", published_at=sample.run_at)
    desk = store.load_desk(sample.desk_id)
    desk.sources = [s for s in desk.sources if s.id == article.source_id]
    desk.id = "track-record-test"
    desk.watchlist = []
    desk.status = "approved"
    store.save_desk(desk)
    result = ingestion.SourceResult(source_id=article.source_id, articles=[item])
    monkeypatch.setattr(ingestion, "fetch_source", lambda *_: result.model_copy(deep=True))
    monkeypatch.setattr(web_search, "search_news", AsyncMock(return_value=[]))
    received = []

    async def respond(agent, payload):
        assert agent is selection.scorer
        received.append(json.loads(payload).get("source_weight", 1.0))
        reply = Mock()
        reply.final_output_as.return_value = selection.Assessment(score=2, reason="Off topic.")
        return reply

    monkeypatch.setattr(selection.Runner, "run", respond)
    for i in range(6):
        result.articles = [] if i == 4 else [item]
        stamp = sample.run_at + timedelta(minutes=i)
        run = daily_run.run_daily(store, desk.id, stamp)
        row, = store.load_brief(desk.id, run.id).source_health
        assert row.underperforming == (i in {2, 3})
        assert row.track_record.fetched == len(result.articles)
        if i == 0:
            normal = store.load_brief(desk.id, run.id)
            for kind in ("outage_test", "planted_error_test"):
                store.save_brief(normal.model_copy(update={"kind": kind}))
            store.save_brief(normal.model_copy(update={"id": "future", "run_at": stamp + timedelta(days=1)}))
    assert received == [1.0, 1.0, 1.0, 0.9, 1.0]
