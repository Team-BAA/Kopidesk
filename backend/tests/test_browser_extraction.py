import os
import sys
from types import SimpleNamespace

import pytest

from backend import browser_extraction as browser
from backend.source_fetch import PublicResource, SourceUnavailable


def test_browser_dependency_is_optional(monkeypatch):
    monkeypatch.setitem(sys.modules, "crawl4ai", None)
    with pytest.raises(SourceUnavailable, match="dependencies are unavailable"):
        browser.rendered_article_text("https://press.test/story", fresh=False)


def test_partial_page_cannot_become_full_text(monkeypatch):
    # Rendering must stop before browser construction, even with the extra installed.
    monkeypatch.setitem(sys.modules, "crawl4ai", SimpleNamespace(
        AsyncWebCrawler=None, BrowserConfig=None, CacheMode=None, CrawlerRunConfig=None))
    url = "https://press.test/story"
    partial = PublicResource(url, {"content-type": "text/html"}, b"<p>Only a prefix</p>", 206)
    monkeypatch.setattr(browser, "read_public_resource", lambda *a, **kw: partial)
    with pytest.raises(SourceUnavailable, match="HTML article"):
        browser.rendered_article_text(url, fresh=False)


@pytest.mark.skipif(os.getenv("KOPIDESK_TEST_BROWSER") != "1",
                    reason="Requires the optional browser extra and installed Chromium")
def test_crawl4ai_renders_external_script_from_fixtures(monkeypatch, tmp_path):
    monkeypatch.setenv("CRAWL4_AI_BASE_DIRECTORY", str(tmp_path))
    monkeypatch.setenv("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    url = "https://press.test/story"
    first = "The new data centre opened on Saturday."
    second = "The operator confirmed capacity at 20 MW."
    markup = f"<article><h1>Campus opening</h1><p>{first} {second}</p></article>"
    pages = {
        url: ("text/html; charset=utf-8", b'<html><body><script src="/story.js"></script></body></html>'),
        "https://press.test/story.js": ("application/javascript",
                                       f"document.body.innerHTML = {markup!r};".encode()),
    }
    reads = []

    def read(address, *, fresh):
        reads.append(address)
        mime, body = pages[address]
        return PublicResource(address, {"content-type": mime}, body)

    monkeypatch.setattr(browser, "read_public_resource", read)
    text = browser.rendered_article_text(url, fresh=True)
    assert first in text and second in text
    assert reads == [url, "https://press.test/story.js"]
