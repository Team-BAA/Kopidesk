import json
from html import unescape
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

import pytest

from backend.brief_email import main, render_email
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
        status = f"{story.label.capitalize()} · {story.checked_claim_count} of {len(story.claims)} claims checked"
        assert status in html and status in plain
    links = Links()
    links.feed(html)
    url, = links.urls
    parts = urlsplit(url)
    assert (parts.scheme, parts.netloc, parts.path) == ("https", "phone.example", "/")
    assert parse_qs(parts.query) == {"desk": [brief.desk_id]} and url in plain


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
    monkeypatch.delenv("KOPIDESK_GMAIL_APP_PASSWORD", raising=False)
    main([brief.desk_id])
    assert "<h1>Outage edition</h1>" in capsys.readouterr().out
