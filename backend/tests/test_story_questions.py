import json
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from backend import claim_checker, story_questions
from backend.load_sample import load_sample
from backend.main import app
from backend.storage import BriefStore


@pytest.fixture
def story_api(tmp_path, monkeypatch):
    path = tmp_path / "sample.db"
    monkeypatch.setenv("KOPIDESK_DB", str(path))
    sample = load_sample(BriefStore(path))
    run = AsyncMock()
    monkeypatch.setattr(story_questions.Runner, "run", run)
    with TestClient(app) as client:
        yield client, f"/desks/{sample.desk_id}/stories/{sample.stories[0].id}", run


def model_result(value):
    response = Mock()
    response.final_output_as.return_value = value
    return response


def verdict(outcome="supported", numbers=(1,)):
    return model_result(claim_checker.SourceVerdicts(verdicts=[{
        "claim_number": 1, "verdict": outcome, "sentence_numbers": list(numbers), "reason": "Fixture assessment.",
    }]))


def recorded(run, answer, passages, *checks):
    statements = [] if answer is None else [{"text": answer, "passages": passages}]
    run.side_effect = [model_result(story_questions.ModelAnswer(statements=statements, partial=False)), *checks]


def test_capacity_answer_uses_only_current_story(story_api):
    client, path, run = story_api
    story = client.get(path).json()
    question = "What capacity did The Edge report for JHB1?"
    recorded(run, "The Edge Malaysia reported 150 MW.",
             [{"article_id": "edge-article", "sentence_numbers": [1]}], verdict())
    response = client.post(path + "/questions", json={"question": question})
    assert response.status_code == 200
    answer = response.json()
    assert answer["covered"] and answer["label"] == "Answer from the sources"
    assert answer["answer"] == "The Edge Malaysia reported 150 MW."
    article = next(a for a in story["articles"] if a["id"] == "edge-article")
    assert answer["sources"] == [{"article_id": article["id"], "outlet": article["outlet"],
                                  "url": article["url"], "sentences": article["sentences"]}]
    writer_call, checker_call = run.await_args_list
    agent, payload = writer_call.args
    checker, evidence = checker_call.args
    assert checker.model == "gpt-6.2-sol"
    assert json.loads(evidence)["sentences"] == article["sentences"]
    assert json.loads(evidence)["outlet"] == article["outlet"]
    assert agent.model == "gpt-6.1-terra" and not agent.tools
    assert json.loads(payload) == {
        "question": question, "articles": [
            {key: a[key] for key in ("id", "outlet", "read_depth", "sentences")}
            for a in story["articles"]
        ],
    }
    assert client.get(path).json() == story


def test_uncovered_returns_plain_answer(story_api):
    client, path, run = story_api
    recorded(run, None, [])
    result = client.post(path + "/questions", json={"question": "What was the land price?"})
    assert result.status_code == 200
    answer = result.json()
    assert not answer["covered"] and answer["sources"] == [] and "don’t cover" in answer["answer"]


@pytest.mark.parametrize("passages", [[], [{"article_id": "another-story", "sentence_numbers": [1]}],
                                      [{"article_id": "edge-article", "sentence_numbers": [777]}]])
def test_invalid_evidence_suppresses_answer(story_api, passages):
    client, path, run = story_api
    recorded(run, "Unattributed answer", passages)
    result = client.post(path + "/questions", json={"question": "Which site?"})
    assert result.status_code == 502
    assert "Unattributed answer" not in result.text


def test_blank_or_unknown_story_skips_model(story_api):
    client, path, run = story_api
    assert client.post(path + "/questions", json={"question": "   "}).status_code == 422
    url = path.rsplit("/", 1)[0] + "/missing/questions"
    assert client.post(url, json={"question": "Which site?"}).status_code == 404
    run.assert_not_awaited()


def test_real_opening_citation_does_not_support_invented_capacity(story_api):
    client, path, run = story_api
    recorded(run, "The Johor campus opened with 9,999 MW.",
             [{"article_id": "dcd-article", "sentence_numbers": [1]}], verdict())
    result = client.post(path + "/questions", json={"question": "What capacity opened?"})
    assert result.status_code == 200
    assert result.json()["covered"] is False
    assert result.json()["sources"] == []
    assert "9,999" not in result.text


@pytest.mark.parametrize(("outcome", "numbers"), [("not_in_source", []), ("contradicted", [1]), ("supported", [2])])
def test_real_citation_does_not_support_unverified_ownership(story_api, outcome, numbers):
    client, path, run = story_api
    recorded(run, "The state government owns the campus.",
             [{"article_id": "dcd-article", "sentence_numbers": [1]}], verdict(outcome, numbers))
    result = client.post(path + "/questions", json={"question": "Who owns the campus?"})
    assert result.status_code == 200
    assert not result.json()["covered"] and not result.json()["sources"]
    assert "government" not in result.text


def test_partial_response_only_shows_verified_statements_and_their_sources(story_api):
    client, path, run = story_api
    opening = "AirTrunk opened JHB1 in Johor."
    reply = story_questions.ModelAnswer(statements=[
        {"text": opening, "passages": [{"article_id": "dcd-article", "sentence_numbers": [1]}]},
        {"text": "The state owns the campus.", "passages": [{"article_id": "edge-article", "sentence_numbers": [1]}]},
    ], partial=False)
    run.side_effect = [model_result(reply), verdict(), verdict("not_in_source", [])]
    result = client.post(path + "/questions", json={"question": "Where is the campus and who owns it?"})
    assert result.status_code == 200
    answer = result.json()
    assert answer["covered"] and opening in answer["answer"] and "don’t cover the rest" in answer["answer"]
    assert "state owns" not in answer["answer"]
    assert [a["article_id"] for a in answer["sources"]] == ["dcd-article"]


def test_checker_cannot_borrow_a_real_but_uncited_sentence(story_api):
    client, path, run = story_api
    store = app.state.brief_store
    brief = store.current_brief("sample-data-centres")
    article = next(a for a in brief.stories[0].articles if a.id == "dcd-article")
    article.sentences.append(story_questions.Sentence(number=2, text="The campus has 90 MW of capacity."))
    store.save_brief(brief)
    recorded(run, "The campus has 90 MW of capacity.",
             [{"article_id": article.id, "sentence_numbers": [1]}], verdict("supported", [2]))
    result = client.post(path + "/questions", json={"question": "What capacity was announced?"})
    assert result.status_code == 200 and not result.json()["covered"]
    assert json.loads(run.await_args.args[1])["sentences"] == [article.sentences[0].model_dump()]


def test_incomplete_checker_result_never_releases_draft(story_api):
    client, path, run = story_api
    recorded(run, "Unverified output.", [{"article_id": "edge-article", "sentence_numbers": [1]}],
             model_result(claim_checker.SourceVerdicts(verdicts=[])))
    result = client.post(path + "/questions", json={"question": "What opened?"})
    assert result.status_code == 502 and "Unverified output" not in result.text
