"""Offline acceptance tests for the ten core claim-checker cases."""

import json

import pytest

from backend.checker_eval import (
    CORE_CASES, MODEL, input_digest, load_cases, load_recording, matches_expected, replay,
)
from backend.models import Evidence


def test_core_cases_are_complete_and_cite_the_original_passages():
    cases = load_cases()
    assert [case.id for case in cases] == list(CORE_CASES)
    for case in cases:
        available = {s.number for s in case.article.sentences}
        assert case.expected_sentences and set(case.expected_sentences) <= available


def test_recorded_checker_and_code_checks():
    cases = load_cases()
    outputs = load_recording(cases)
    results = replay(cases, outputs)
    failures = [case_id for case_id, passed in results.items() if not passed]
    assert not failures, f"{MODEL}: {len(results) - len(failures)}/10 passed; failed {failures}"


@pytest.mark.parametrize("change", [
    {"verdict": "not_in_source"},
    {"article_id": "another-source"},
    {"sentence_numbers": [1, 99]},
    {"quote_check_passed": False},
    {"number_check_passed": False},
])
def test_supported_control_needs_the_right_checked_evidence(change):
    case = load_cases()[0]
    evidence = Evidence(
        article_id=case.article.id, verdict="supported", sentence_numbers=[1],
        quote_check_passed=True, number_check_passed=True,
    )
    assert matches_expected(case, evidence)
    assert not matches_expected(case, evidence.model_copy(update=change))


@pytest.mark.parametrize("problem", ["missing case", "other model", "stale input"])
def test_replay_rejects_incomplete_or_unrelated_recordings(tmp_path, problem):
    cases = load_cases()
    # Deliberately unusable responses. Metadata must fail before any case is scored.
    data = {"model": MODEL, "input_digest": input_digest(cases), "outputs": dict.fromkeys(CORE_CASES)}
    if problem == "missing case":
        del data["outputs"]["C03"]
        message = "all ten"
    elif problem == "other model":
        data["model"] = "another model"
        message = "does not match"
    else:
        cases[0].claim += " Changed input."
        message = "does not match"
    path = tmp_path / "recording.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_recording(cases, path)

@pytest.mark.parametrize("citations,accepted", [
    ([3], True), ([1, 3], True), ([1], False), ([2, 3], False), ([1, 2, 3], False),
])
def test_project_cost_citation_can_include_project_identity(citations, accepted):
    case = load_cases()[1]
    assert case.id == "C02"
    raw = Evidence(article_id=case.article.id, verdict="supported", sentence_numbers=citations)
    assert replay([case], {case.id: raw}) == {case.id: accepted}
