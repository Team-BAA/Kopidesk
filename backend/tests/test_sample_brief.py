import json

import pytest
from fastapi.testclient import TestClient

from backend.code_checks import apply_code_checks
from backend.load_sample import SAMPLE_FILE, load_sample
from backend.main import app
from backend.models import Brief, Evidence, claim_strength
from backend.storage import BriefStore


def test_sample_matches_the_full_brief_contract():
    sample = json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))["brief"]
    # Including defaults makes a newly added optional field visible to this test.
    assert Brief.model_validate(sample).model_dump(mode="json") == sample


def test_sample_checked_citations_and_story_counts_replay(tmp_path):
    brief = load_sample(BriefStore(tmp_path / "brief.db"))
    for story in brief.stories:
        articles = {a.id: a for a in story.articles}
        checked = 0
        for claim in story.claims:
            replayed = []
            for citation in claim.evidence:
                assert isinstance(citation, Evidence)
                article = articles[citation.article_id]
                raw = citation.model_copy(update={"quote_check_passed": False, "number_check_passed": False})
                result = apply_code_checks(claim.text, article, raw)
                if article.read_depth == "full_text" and citation.verdict == "supported":
                    assert result == citation, (claim.id, article.id, result.reason)
                replayed.append(result)
            label, verified = claim_strength(claim.model_copy(update={"evidence": replayed}), articles)
            assert label == claim.label, claim.id
            checked += verified
        assert checked == story.checked_claim_count, story.id


@pytest.mark.parametrize("depth", ["summary_only", "web_search"])
def test_sample_passages_alone_cannot_mark_an_excerpt_checked(tmp_path, depth):
    brief = load_sample(BriefStore(tmp_path / "brief.db"))
    story = next(s for s in brief.stories if s.id == "johor-campus")
    claim, = story.claims
    excerpts = {a.id: a.model_copy(update={"read_depth": depth}) for a in story.articles}
    assert claim_strength(claim, excerpts) == ("unconfirmed", False)


def test_older_health_rows_default_to_unflagged():
    sample = json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))["brief"]
    for row in sample["source_health"]:
        del row["underperforming"]
    assert all(not row.underperforming for row in Brief.model_validate(sample).source_health)


def test_sample_covers_the_reader_views(tmp_path):
    store = BriefStore(tmp_path / "brief.sqlite3")
    brief = load_sample(store)
    assert load_sample(store) == store.current_brief(brief.desk_id) == brief
    desk = store.load_desk(brief.desk_id)
    assert len(brief.stories) == 5
    assert {s.label for s in brief.stories} == {"confirmed", "reported", "unconfirmed"}
    assert {s.status for s in brief.stories} == {"new", "updated"}
    for story in brief.stories:
        assert set(story.why_it_matters) == {"executive", "finance", "sales"}
        assert all(article.sentences for article in story.articles)
    assert any(a.language in {"ms", "zh"} for s in brief.stories for a in s.articles)
    assert len(brief.corrections) == 2
    assert any(s.disagreements for s in brief.stories)
    assert any(t.id in desk.pinned_thread_ids and t.events for t in brief.threads)
    assert any(h.status != "ok" for h in brief.source_health)
    assert brief.left_out and brief.talking_points and brief.coverage_footer


@pytest.mark.parametrize("kind", ["outage_test", "planted_error_test"])
def test_read_endpoints_follow_the_selected_snapshot(tmp_path, monkeypatch, kind):
    path = tmp_path / "brief.sqlite3"
    monkeypatch.setenv("KOPIDESK_DB", str(path))
    store = BriefStore(path)
    normal = load_sample(store)
    demo = normal.model_copy(deep=True)
    demo.kind = kind
    demo.stories[0].why_it_matters["executive"] = "A change in the demo snapshot."
    demo.source_health[0].status = "down"
    store.save_brief(demo)
    prefix = f"/desks/{normal.desk_id}"

    with TestClient(app) as client:
        def check_views(snapshot):
            expected = snapshot.model_dump(mode="json")
            story = expected["stories"][0]
            assert client.get(f"{prefix}/brief").json() == expected
            assert client.get(f"{prefix}/stories/{story['id']}").json() == story
            assert client.get(f"{prefix}/source-health").json() == expected["source_health"]

        check_views(normal)
        store.select_demo_brief(demo.desk_id, demo.kind, demo.id)
        check_views(demo)
        store.reset_selection(normal.desk_id)
        check_views(normal)
        assert client.get(f"{prefix}/stories/missing").status_code == 404
        assert client.get("/desks/missing/brief").status_code == 404
        assert client.get("/docs").status_code == 200


def test_pinned_event_counts_are_in_the_saved_sample_and_old_briefs_still_load(tmp_path):
    store = BriefStore(tmp_path / "sample.db")
    sample = load_sample(store)
    counts = {thread.id: len(thread.events) for thread in sample.threads}
    assert [s.timeline_event_count for s in sample.stories] == [
        counts.get(s.thread_id, 0) for s in sample.stories
    ]
    legacy = sample.model_dump(mode="json")
    for story in legacy["stories"]:
        del story["timeline_event_count"]
    # Older snapshots did not record which threads were pinned at publication.
    assert all(s.timeline_event_count is None for s in Brief.model_validate(legacy).stories)


def test_reader_lists_desks_with_normal_briefs_and_can_bypass_active_demo(tmp_path, monkeypatch):
    monkeypatch.setenv("KOPIDESK_DB", str(tmp_path / "brief.db"))
    with TestClient(app) as client:
        store = app.state.brief_store
        normal = load_sample(store)
        desk = store.load_desk(normal.desk_id)
        other = desk.model_copy(update={"id": "regional-commerce", "name": "Regional commerce"})
        store.save_desk(other)
        demo = normal.model_copy(update={"kind": "outage_test"})
        store.save_brief(demo)
        store.select_demo_brief(desk.id, demo.kind, demo.id)
        store.save_brief(demo.model_copy(update={"desk_id": other.id}))
        assert client.get("/desks").json() == [{"id": desk.id, "name": desk.name}]
        store.save_brief(normal.model_copy(update={"desk_id": other.id, "desk_name": other.name}))
        assert {d["id"] for d in client.get("/desks").json()} == {desk.id, other.id}
        # The explicitly saved demo desk opens first, even when it was added later.
        saved = other.model_copy(update={"id": "featured", "name": "Featured", "status": "approved"})
        store.approve_desk(saved, demo_backup=True)
        store.save_brief(normal.model_copy(update={"desk_id": saved.id, "desk_name": saved.name}))
        assert client.get("/desks").json()[0]["id"] == saved.id
        url = f"/desks/{desk.id}/brief"
        assert client.get(url, params={"edition": "normal"}).json() == normal.model_dump(mode="json")
        assert client.get(url).json()["kind"] == "outage_test"

def test_older_brief_has_no_translations():
    data = json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))["brief"]
    del data["quote_glosses"]
    assert Brief.model_validate(data).quote_glosses == {}
