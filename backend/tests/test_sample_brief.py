import json

import pytest
from fastapi.testclient import TestClient

from backend.load_sample import SAMPLE_FILE, load_sample
from backend.main import app
from backend.models import Brief
from backend.storage import BriefStore


def test_sample_matches_the_full_brief_contract():
    sample = json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))["brief"]
    # Including defaults makes a newly added optional field visible to this test.
    assert Brief.model_validate(sample).model_dump(mode="json") == sample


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


def test_older_brief_has_no_translations():
    data = json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))["brief"]
    del data["quote_glosses"]
    assert Brief.model_validate(data).quote_glosses == {}
