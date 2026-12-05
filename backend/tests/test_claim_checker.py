import asyncio
import json
from unittest.mock import AsyncMock, Mock

import pytest
from agents import AgentOutputSchema

from backend import claim_checker
from backend.models import Article, WriterDraft


def article(key, language, lines, depth="full_text"):
    return Article(id=key, source_id=key, outlet=key, language=language, source_type="trade",
                   url=f"https://example.invalid/{key}", read_depth=depth,
                   sentences=[{"number": n, "text": text} for n, text in lines])


def draft(*claims):
    return WriterDraft(headline="Draft headline", summary=["Draft summary"], claims=[
        {"text": text, "article_ids": ids} for text, ids in claims
    ])


def reply(*rows):
    result = Mock()
    result.final_output_as.return_value = claim_checker.SourceVerdicts(verdicts=[
        dict(claim_number=i, verdict=v, sentence_numbers=ns, reason=why) for i, v, ns, why in rows
    ])
    return result


def test_every_claim_checked_against_every_article_in_the_original_language(monkeypatch):
    ms = article("ms", "ms", [(7, "Kapasiti fasa pertama ialah 40 MW.")])
    zh = article("zh", "zh", [(3, "首期容量为40 MW。")], "summary_only")
    story = draft(("The first phase has 40 MW of capacity.", ["ms", "zh", "ms"]),
                  ("The first phase has 60 MW of capacity.", ["ms"]))
    run = AsyncMock(side_effect=[
        reply((1, "supported", [3], "Stated."), (2, "supported", [3], "Model missed the mismatch.")),
        reply((2, "supported", [7], "The capacity matches."), (1, "supported", [7], "Stated.")),
    ])
    monkeypatch.setattr(claim_checker.Runner, "run", run)
    evidence = asyncio.run(claim_checker.check_story(story, [zh, ms, article("unused", "en", [])]))

    assert [[e.article_id for e in row] for row in evidence] == [["ms", "zh", "unused"], ["ms", "zh", "unused"]]
    assert all(e.verdict == "supported" and e.quote_check_passed and e.number_check_passed
               for e in evidence[0][:2])
    assert all(row[-1].verdict == "not_in_source" and not row[-1].quote_check_passed for row in evidence)
    assert evidence[1][1].verdict == "contradicted" and not evidence[1][1].number_check_passed
    wrong = evidence[1][0]
    assert wrong.verdict == "contradicted" and wrong.quote_check_passed and not wrong.number_check_passed
    assert ms.sentences[0].text in wrong.reason
    assert run.await_count == 2
    for call, source, numbers in zip(run.await_args_list, [zh, ms], [[1, 2], [1, 2]], strict=True):
        agent, payload = call.args
        assert agent.model == "gpt-6.2-sol" and not agent.tools
        assert call.kwargs["max_turns"] == 1
        assert AgentOutputSchema(agent.output_type).is_strict_json_schema()
        assert json.loads(payload) == {
            "claims": [{"number": n, "text": story.claims[n - 1].text} for n in numbers],
            "sentences": [s.model_dump() for s in source.sentences],
        }


def test_core_contradiction_and_invented_detail(monkeypatch):
    # C09 and C10 from docs/checker-cases.md and the #29 core set.
    planned = article("P-C", "en", [(2, "The company has not yet received planning approval.")])
    location = article("P-A", "en", [(1, "The campus is in Kulai, Johor.")])
    story = draft(("Southern Cross Compute has received approval.", ["P-C"]),
                  ("JHR2 will be built in Sedenak Tech Park.", ["P-A"]))
    monkeypatch.setattr(claim_checker.Runner, "run", AsyncMock(side_effect=[
        reply((1, "contradicted", [2], "The application is pending."), (2, "not_in_source", [], "Silent.")),
        reply((2, "not_in_source", [1], "Kulai is named, but no tech park is named."), (1, "not_in_source", [], "Silent.")),
    ]))
    first, second = asyncio.run(claim_checker.check_story(story, [planned, location]))
    assert first[0].verdict == "contradicted" and planned.sentences[0].text in first[0].reason
    assert second[0].verdict == "not_in_source"


def test_recording_adapter_returns_raw_evidence_only(monkeypatch):
    # C04 deliberately receives a false model support to distinguish recording from production.
    passage = article("P-A", "en", [(2, "The company expects the first 40 MW phase to be ready in Q3 2027.")])
    text = "JHR2's first phase will provide 60 MW."
    monkeypatch.setattr(claim_checker.Runner, "run", AsyncMock(
        return_value=reply((1, "supported", [2], "Capacity matches."))))
    raw = asyncio.run(claim_checker.check_claim(text, passage, model="gpt-6.2-sol"))
    assert raw.verdict == "supported" and raw.sentence_numbers == [2]
    assert not raw.quote_check_passed and not raw.number_check_passed
    checked, = asyncio.run(claim_checker.check_story(draft((text, ["P-A"])), [passage]))
    assert checked[0].verdict == "contradicted"


@pytest.mark.parametrize("numbers", [[], [1, 1], [1, 3]])
def test_incomplete_or_misassigned_batch_fails_closed(monkeypatch, numbers):
    passage = article("a", "en", [(1, "Planning approval is pending.")])
    story = draft(("Approval is pending.", ["a"]), ("Approval was granted.", ["a"]))
    monkeypatch.setattr(claim_checker.Runner, "run", AsyncMock(
        return_value=reply(*[(n, "supported", [1], "Stated.") for n in numbers])))
    with pytest.raises(ValueError):
        asyncio.run(claim_checker.check_story(story, [passage]))


def test_unknown_sentence_cannot_support_a_claim(monkeypatch):
    passage = article("a", "en", [(1, "The campus is in Kulai.")])
    monkeypatch.setattr(claim_checker.Runner, "run", AsyncMock(
        return_value=reply((1, "supported", [99], "Stated."))))
    checked, = asyncio.run(claim_checker.check_story(draft(("It is in Sedenak.", ["a"])), [passage]))
    assert checked[0].verdict == "not_in_source" and not checked[0].quote_check_passed
    assert not checked[0].sentence_numbers


def test_silent_source_retains_the_checkers_reason(monkeypatch):
    passage = article("P-C", "en", [(4, "A spokesperson declined to comment on the expected cost.")])
    reason = "The passage gives no reason for choosing the site."
    monkeypatch.setattr(claim_checker.Runner, "run", AsyncMock(
        return_value=reply((1, "not_in_source", [], reason))))
    row, = asyncio.run(claim_checker.check_story(draft(("Cheaper land motivated the choice.", ["P-C"])),
                                                 [passage]))
    assert row[0].verdict == "not_in_source" and row[0].reason == reason
    assert not row[0].quote_check_passed and not row[0].number_check_passed


def test_unknown_article_rejected_before_model_calls(monkeypatch):
    run = AsyncMock()
    monkeypatch.setattr(claim_checker.Runner, "run", run)
    story = draft(("First.", ["a"]), ("Second.", ["missing"]))
    with pytest.raises(ValueError, match="missing"):
        asyncio.run(claim_checker.check_story(story, [article("a", "en", [])]))
    run.assert_not_awaited()
