import json
from html import unescape
from html.parser import HTMLParser
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import pytest
import urllib3

from backend.brief_email import main, render_email, send_once
from backend.load_sample import SAMPLE_FILE, load_sample
from backend.models import Brief
from backend.storage import BriefStore


@pytest.fixture
def brief():
    return Brief.model_validate(json.loads(SAMPLE_FILE.read_text())["brief"])


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.urls.append(dict(attrs)["href"])


def test_email_matches_checked_snapshot_and_links_to_its_desk(brief):
    brief.desk_id = "Johor & Australia/数据"
    message = render_email(brief, "https://phone.example/")
    html = message.get_body(preferencelist=("html",)).get_content()
    plain = message.get_body(preferencelist=("plain",)).get_content()
    for story in brief.stories:
        for line in [story.headline, *story.summary]:
            assert line.text in unescape(html) and line.text in plain
        label = story.label.capitalize()
        count = f"{story.checked_claim_count} of {len(story.claims)} claims checked"
        assert label in html and label in plain and count in html and count in plain
    links = Links()
    links.feed(html)
    url, = links.urls
    parts = urlsplit(url)
    assert (parts.scheme, parts.netloc, parts.path) == ("https", "phone.example", "/")
    assert parse_qs(parts.query) == {"desk": [brief.desk_id]} and url in plain


@pytest.mark.parametrize(("checked", "glyph"), [(0, "✗"), (1, "!"), (2, "✓")])
def test_email_claim_count_states(brief, checked, glyph):
    story = brief.stories[0]
    story.claims = story.claims[:1] * 2
    story.checked_claim_count = checked
    message = render_email(brief, "https://phone.example")
    for part in ("html", "plain"):
        body = message.get_body(preferencelist=(part,)).get_content()
        assert f"{glyph} {checked} of 2 claims checked" in body
        assert "5 Dec 2026" in body


def test_markup_from_a_story_is_literal_text(brief):
    brief.stories[0].headline.text = '<img src="x"> A & B'
    body = render_email(brief, "https://phone.example").get_body().get_content()
    assert "<img" not in body and "&lt;img" in body and "A &amp; B" in body


def test_empty_edition_still_has_a_page_link(brief):
    brief.stories.clear()
    body = render_email(brief, "https://phone.example").get_body().get_content()
    assert "No stories in this edition." in body and "Open the desk" in body


@pytest.mark.parametrize("url", ["", "file:///tmp/a", "javascript:hello", "https://me@phone.example"])
def test_requires_an_app_origin(brief, url):
    with pytest.raises(ValueError):
        render_email(brief, url)


def test_preview_reads_the_currently_selected_stored_brief(tmp_path, monkeypatch, capsys):
    db = tmp_path / "brief.db"
    store = BriefStore(db)
    brief = load_sample(store)
    selected = brief.model_copy(deep=True, update={"id": "outage", "kind": "outage_test", "desk_name": "Outage edition"})
    store.save_brief(selected)
    store.select_demo_brief(selected.desk_id, selected.kind, selected.id)
    monkeypatch.setenv("KOPIDESK_DB", str(db))
    monkeypatch.setenv("KOPIDESK_PUBLIC_URL", "https://phone.example")
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    main([brief.desk_id])
    assert "<h1>Outage edition</h1>" in capsys.readouterr().out


@pytest.fixture
def resend_request(monkeypatch):
    monkeypatch.setenv("KOPIDESK_EMAIL_FROM", "brief@sender.example")
    monkeypatch.setenv("KOPIDESK_EMAIL_TO", "phone@recipient.example")
    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    request = Mock(return_value=urllib3.HTTPResponse(status=200, body=b'{"id":"email-id"}'))
    monkeypatch.setattr(urllib3, "request", request)
    return request


def test_resend_receives_both_bodies_and_suppresses_duplicate(tmp_path, brief, resend_request):
    message = render_email(brief, "https://phone.example")
    store = BriefStore(tmp_path / "brief.db")
    assert send_once(store, brief, message) == "email-id"
    args, kwargs = resend_request.call_args
    assert args == ("POST", "https://api.resend.com/emails")
    assert kwargs["json"] == {
        "from": "brief@sender.example", "to": ["phone@recipient.example"], "subject": message["Subject"],
        "text": message.get_body(preferencelist=("plain",)).get_content(),
        "html": message.get_body(preferencelist=("html",)).get_content(),
    }
    assert kwargs["headers"]["Authorization"] == "Bearer test-key"
    assert kwargs["headers"]["Idempotency-Key"] and not kwargs["redirect"] and not kwargs["retries"]
    with pytest.raises(ValueError, match="Already attempted"):
        send_once(BriefStore(store.path), brief, message)
    resend_request.assert_called_once()


@pytest.mark.parametrize("status", [401, 422, 429])
def test_explicit_rejection_allows_retry(tmp_path, brief, resend_request, status):
    store = BriefStore(tmp_path / "brief.db")
    message = render_email(brief, "https://phone.example")
    resend_request.side_effect = [urllib3.HTTPResponse(status=status), resend_request.return_value]
    with pytest.raises(ValueError, match=f"HTTP {status}"):
        send_once(store, brief, message)
    assert send_once(store, brief, message) == "email-id"
    first, retry = resend_request.call_args_list
    assert first.kwargs["headers"]["Idempotency-Key"] == retry.kwargs["headers"]["Idempotency-Key"]


@pytest.mark.parametrize("result", [
    urllib3.exceptions.ReadTimeoutError(None, "/emails", "timeout"),
    urllib3.HTTPResponse(status=503),
    urllib3.HTTPResponse(status=200, body=b"{}"),
])
def test_uncertain_submission_stays_reserved(tmp_path, brief, resend_request, result):
    store = BriefStore(tmp_path / "brief.db")
    message = render_email(brief, "https://phone.example")
    resend_request.side_effect = [result]
    with pytest.raises(ValueError, match="status unknown"):
        send_once(store, brief, message)
    with pytest.raises(ValueError, match="Already attempted"):
        send_once(store, brief, message)
    resend_request.assert_called_once()
