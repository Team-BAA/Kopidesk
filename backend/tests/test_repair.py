import asyncio
from unittest.mock import AsyncMock

import pytest

from backend import repair
from backend.load_sample import load_sample
from backend.models import DraftClaim, Evidence
from backend.storage import BriefStore


def verdict(story, outcome, index=0):
    return Evidence(article_id=story.articles[index].id, verdict=outcome,
                    sentence_numbers=[] if outcome == "not_in_source" else [1],
                    quote_check_passed=outcome != "not_in_source",
                    number_check_passed=outcome == "supported", reason="Recorded assessment.")


@pytest.mark.parametrize("second", ["supported", "contradicted", "not_in_source"])
def test_single_repair_keeps_original_and_removal_evidence(tmp_path, monkeypatch, second):
    store = BriefStore(tmp_path / "db")
    brief = load_sample(store)
    story = brief.stories[1]
    brief.stories = [story]
    brief.corrections = []
    before = story.claims[0].text
    change = "The operator estimated a revised investment."
    initial = [verdict(story, "contradicted")]
    check = AsyncMock(side_effect=[[initial], [[verdict(story, second)]]])
    rewrite = AsyncMock(return_value=change)
    monkeypatch.setattr(repair.claim_checker, "check_story", check)
    monkeypatch.setattr(repair, "rewrite_claim", rewrite)
    result = asyncio.run(repair.check_brief(brief))
    store.save_brief(result)
    saved = store.current_brief(brief.desk_id)
    assert rewrite.await_count == 1 and check.await_count == 2
    assert check.await_args.args[0].claims == [DraftClaim(text=change, article_ids=[story.articles[0].id])]
    correction, = saved.corrections
    assert correction.before == before and correction.evidence[0].sentence_numbers == [1]
    if second == "supported":
        published, = saved.stories
        assert published.claims[0].text == correction.after == change
        assert published.headline.text == change and published.checked_claim_count == 1
        assert published.label == published.claims[0].label == "confirmed"
        assert published.draft.claims[0].text == before
    else:
        assert correction.after is None and saved.quiet_day
        assert saved.stories == [] and saved.funnel.published_stories == 0
        assert saved.withheld_stories[0].draft == story.draft
    assert saved.talking_points != brief.talking_points


def test_disagreement_and_weakest_claim_control_story_label(tmp_path, monkeypatch):
    story = load_sample(BriefStore(tmp_path / "db")).stories[0].model_copy(deep=True)
    other = story.claims[0].model_copy(deep=True, update={"id": "other"})
    story.claims.append(other)
    story.summary[0].claim_ids.append("other")
    story.draft.claims.append(story.draft.claims[0].model_copy(deep=True))
    first = [verdict(story, "supported"), verdict(story, "supported", 1)]
    second = [verdict(story, "not_in_source"), verdict(story, "supported", 1)]
    monkeypatch.setattr(repair.claim_checker, "check_story", AsyncMock(return_value=[first, second]))
    checked, changes = asyncio.run(repair.check_one_story(story))
    assert [c.label for c in checked.claims] == ["reported", "unconfirmed"]
    assert checked.checked_claim_count == 2 and checked.label == "unconfirmed"
    assert not checked.disagreements and not changes  # A silent source does not dispute the claim.
    story.articles[1].read_depth = "web_search"
    checked, _ = asyncio.run(repair.check_one_story(story))
    assert checked.checked_claim_count == 1 and checked.label == "unconfirmed"


def test_unchanged_rewrite_cannot_overturn_a_contradiction(tmp_path, monkeypatch):
    story = load_sample(BriefStore(tmp_path / "db")).stories[1]
    check = AsyncMock(return_value=[[verdict(story, "contradicted")]])
    monkeypatch.setattr(repair.claim_checker, "check_story", check)
    monkeypatch.setattr(repair, "rewrite_claim", AsyncMock(return_value=story.draft.claims[0].text))
    _, changes = asyncio.run(repair.check_one_story(story))
    assert changes[0].after is None and check.await_count == 1


def test_uncited_conflict_is_repaired_and_its_original_passage_survives(tmp_path, monkeypatch):
    story = load_sample(BriefStore(tmp_path / "db")).stories[1]
    cited, other = story.articles
    assert story.draft.claims[0].article_ids == [cited.id]
    before = [verdict(story, "supported"), verdict(story, "contradicted", 1)]
    after = [verdict(story, "supported"), verdict(story, "not_in_source", 1)]
    monkeypatch.setattr(repair.claim_checker, "check_story", AsyncMock(side_effect=[[before], [after]]))
    monkeypatch.setattr(repair, "rewrite_claim", AsyncMock(return_value="AWS described its own investment estimate."))
    published, changes = asyncio.run(repair.check_one_story(story))
    assert changes[0].evidence == before and published.claims[0].evidence == after
    difference, = published.disagreements
    assert other.outlet in difference.description and other.sentences[0].text in difference.description
