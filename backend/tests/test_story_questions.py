import json
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from backend import story_questions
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


def recorded(run, answer, passages):
    response = Mock()
    response.final_output_as.return_value = story_questions.ModelAnswer(
        answer=answer, passages=passages
    )
    run.return_value = response


def test_capacity_answer_uses_only_current_story(story_api):
    client, path, run = story_api
    story = client.get(path).json()
    question = "What capacity did The Edge report for JHB1?"
    recorded(run, "The Edge Malaysia reported 150 MW.",
             [{"article_id": "edge-article", "sentence_numbers": [1]}])
    response = client.post(path + "/questions", json={"question": question})
    assert response.status_code == 200
    answer = response.json()
    assert answer["covered"] and answer["label"] == "Answer from the sources"
    article = next(a for a in story["articles"] if a["id"] == "edge-article")
    assert answer["sources"] == [{"article_id": article["id"], "outlet": article["outlet"],
                                  "url": article["url"], "sentences": article["sentences"]}]
    agent, payload = run.await_args.args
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
