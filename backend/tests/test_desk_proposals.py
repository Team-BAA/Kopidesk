import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from agents import AgentOutputSchema, trace
from fastapi.testclient import TestClient

from backend import desk_proposals as desks
from backend.main import app


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(desks, "DATABASE", tmp_path / "drafts.db")
    monkeypatch.setattr(desks, "CANDIDATES", tmp_path / "sources.md")
    monkeypatch.setattr(desks, "trace", lambda name: trace(name, disabled=True))
    return TestClient(app)


def request_data():
    return {
        "industry": "Data centres", "company_lens": "Johor operator",
        "regions": ["Malaysia"], "languages": ["en"], "roles": ["executive"],
    }


@pytest.mark.parametrize("has_candidates", [True, False])
def test_proposal_saved_as_draft(setup, monkeypatch, has_candidates):
    notes = "Example vendor newsroom" if has_candidates else ""
    if has_candidates:
        desks.CANDIDATES.write_text(notes, encoding="utf-8")
    proposal = desks.Proposal.model_validate({
        "sources": [{"name": "Example vendor", "site": "https://example.org",
                     "feed_address": None, "type": "vendor", "language": "en"}],
        "watchlist": {"companies": ["Operator"], "customers": [], "regulators": []},
        "signals": ["Capacity changes"], "exclusions": ["Marketing"],
    })
    result = Mock()
    result.raw_responses = [SimpleNamespace(output=[
        SimpleNamespace(type="web_search_call", status="completed")
    ])]
    result.final_output_as.return_value = proposal
    run = AsyncMock(return_value=result)
    monkeypatch.setattr(desks.Runner, "run", run)

    response = setup.post("/desks/drafts", json=request_data())
    assert response.status_code == 201, response.text
    draft = response.json()
    assert draft["status"] == "draft"
    assert draft["used_candidate_list"] is has_candidates
    assert draft["proposal"] == proposal.model_dump(mode="json")
    assert setup.get(f"/desks/drafts/{draft['id']}").json() == draft

    agent, payload = run.await_args.args
    assert json.loads(payload) == {"desk": request_data(), "candidate_sources": notes}
    assert agent.tools[0].name == "web_search"
    assert agent.model_settings.tool_choice == "required"
    assert AgentOutputSchema(agent.output_type).is_strict_json_schema()


def test_incomplete_search_does_not_save(setup, monkeypatch):
    run = AsyncMock(return_value=SimpleNamespace(raw_responses=[]))
    monkeypatch.setattr(desks.Runner, "run", run)
    assert setup.post("/desks/drafts", json=request_data()).status_code == 502
    assert not desks.DATABASE.exists()
    assert setup.get(f"/desks/drafts/{uuid4()}").status_code == 404
