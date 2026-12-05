import json
import sqlite3
from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.models import Brief, Desk
from backend.storage import BriefStore


@pytest.fixture
def sample():
    path = Path(__file__).parent / "fixtures" / "stored_run.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_stored_run_round_trip(tmp_path, sample):
    db = tmp_path / "desk.sqlite3"
    desk = Desk.model_validate(sample["desk"])
    brief = Brief.model_validate(sample["brief"])
    store = BriefStore(db)
    store.save_desk(desk)
    store.save_brief(brief)

    reader = BriefStore(db)
    saved = reader.latest_brief(desk.id)
    assert reader.load_desk(desk.id) == desk
    assert saved == brief
    assert saved.corrections[1].after is None
    story = saved.stories[0]
    citation = story.claims[0].evidence[0]
    article = next(a for a in story.articles if a.id == citation.article_id)
    assert [s.text for s in article.sentences if s.number in citation.sentence_numbers] == [
        "Kapasiti yang dirancang ialah 20 MW."
    ]


def test_planted_marker_is_per_correction_and_defaults_for_older_records(tmp_path, sample):
    data = sample["brief"]
    data["kind"] = "planted_error_test"
    planted, ordinary = data["corrections"]
    planted["planted"] = True
    assert "planted" not in ordinary

    store = BriefStore(tmp_path / "desk.sqlite3")
    store.save_desk(Desk.model_validate(sample["desk"]))
    store.save_brief(Brief.model_validate(data))
    saved = store.latest_brief(data["desk_id"], "planted_error_test")
    assert [entry.planted for entry in saved.corrections] == [True, False]


def test_latest_brief_is_scoped_to_desk_kind_and_run_time(tmp_path, sample):
    store = BriefStore(tmp_path / "desk.sqlite3")
    for desk_id in ("south", "north"):
        store.save_desk(Desk.model_validate({**sample["desk"], "id": desk_id}))
    for desk, kind, run_id, run_at in [
        ("south", "normal", "new", "2026-12-05T08:30:00+08:00"),
        ("south", "normal", "old", "2026-12-05T00:00:00Z"),
        ("south", "outage_test", "new", "2026-12-05T01:00:00Z"),
        ("south", "planted_error_test", "new", "2026-12-05T02:00:00Z"),
        ("north", "normal", "north-run", "2026-12-06T00:00:00Z"),
    ]:
        store.save_brief(Brief.model_validate({
            **sample["brief"], "id": run_id, "desk_id": desk, "kind": kind, "run_at": run_at,
        }))

    for kind in ("outage_test", "planted_error_test"):
        assert store.latest_brief("south", kind).kind == kind
    assert store.latest_brief("south").kind == "normal"
    assert store.latest_brief("south").id == "new"
    assert store.load_brief("south", "old").id == "old"
    assert store.latest_brief("north").id == "north-run"
    assert store.latest_brief("missing") is None


@pytest.mark.parametrize("depth, verdict, quote, numbers", [
    ("summary_only", "supported", True, True),
    ("web_search", "supported", True, True),
    ("full_text", "contradicted", True, True),
    ("full_text", "not_in_source", True, True),
    ("full_text", "supported", False, True),
    ("full_text", "supported", True, False),
])
def test_only_verified_full_text_counts(sample, depth, verdict, quote, numbers):
    story = sample["brief"]["stories"][0]
    story["label"] = "unconfirmed"
    story["articles"][0]["read_depth"] = depth
    story["claims"][0]["evidence"][0].update(
        verdict=verdict, quote_check_passed=quote, number_check_passed=numbers,
    )
    with pytest.raises(ValidationError, match="checked_claim_count"):
        Brief.model_validate(sample["brief"])
    story["checked_claim_count"] = 0
    Brief.model_validate(sample["brief"])


@pytest.mark.parametrize("article, numbers", [
    ("missing", [1]), ("report", [2]), ("release", []),
])
def test_evidence_points_into_the_cited_article(sample, article, numbers):
    evidence = sample["brief"]["stories"][0]["claims"][0]["evidence"][0]
    evidence.update(article_id=article, sentence_numbers=numbers)
    with pytest.raises(ValidationError):
        Brief.model_validate(sample["brief"])


def test_one_claim_cited_twice_counts_once_and_retains_both_verdicts(tmp_path, sample):
    story = sample["brief"]["stories"][0]
    story["claims"][0]["evidence"].append({
        "article_id": "report", "verdict": "not_in_source", "sentence_numbers": [],
    })
    store = BriefStore(tmp_path / "desk.sqlite3")
    store.save_desk(Desk.model_validate(sample["desk"]))
    brief = Brief.model_validate(sample["brief"])
    store.save_brief(brief)
    assert store.latest_brief(brief.desk_id) == brief

    # A later in-memory edit cannot overwrite the valid stored snapshot.
    second = brief.stories[0].claims[0].evidence[1]
    second.verdict = "contradicted"
    second.sentence_numbers = [1]
    with pytest.raises(ValidationError, match="checked_claim_count"):
        store.save_brief(brief)
    saved = store.latest_brief(brief.desk_id).stories[0]
    assert saved.checked_claim_count == 1
    assert saved.claims[0].evidence[1].verdict == "not_in_source"


def test_quiet_day_belongs_to_an_existing_desk(tmp_path, sample):
    data = sample["brief"]
    data.update(quiet_day=True, stories=[], corrections=[], threads=[], talking_points=[], audio={})
    data["funnel"]["published_stories"] = 0
    brief = Brief.model_validate(data)
    store = BriefStore(tmp_path / "desk.sqlite3")
    with pytest.raises(sqlite3.IntegrityError):
        store.save_brief(brief)
    assert store.latest_brief(brief.desk_id) is None
    store.save_desk(Desk.model_validate(sample["desk"]))
    store.save_brief(brief)
    assert store.latest_brief(brief.desk_id) == brief


def test_writer_citation_has_no_checker_result(tmp_path, sample):
    story = sample["brief"]["stories"][0]
    claim = story["claims"][0]
    pending = {"article_id": "report", "status": "pending"}
    claim["evidence"].append(pending)
    # Even with a supported first source, a pending second source is still unchecked.
    story["label"] = "unconfirmed"
    with pytest.raises(ValidationError, match="checked_claim_count"):
        Brief.model_validate(sample["brief"])
    story["checked_claim_count"] = 0
    brief = Brief.model_validate(sample["brief"])
    store = BriefStore(tmp_path / "brief.sqlite3")
    store.save_desk(Desk.model_validate(sample["desk"]))
    store.save_brief(brief)
    assert store.current_brief(brief.desk_id) == brief

    for change in ({"article_id": "unknown"}, {"verdict": None}, {"verdict": "supported"},
                   {"sentence_numbers": [1]},
                   {"quote_check_passed": True}, {"number_check_passed": True}):
        claim["evidence"][-1] = {**pending, **change}
        with pytest.raises(ValidationError):
            Brief.model_validate(sample["brief"])
    claim["evidence"][-1] = pending
    sample["brief"]["corrections"][0]["evidence"] = [pending]
    with pytest.raises(ValidationError):
        Brief.model_validate(sample["brief"])
