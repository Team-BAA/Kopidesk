"""Render explicitly selected publishers through the desk's public, robots-aware reader."""

import asyncio
import os
from urllib.parse import urldefrag, urlsplit

import trafilatura
from pydantic import HttpUrl

from backend.source_fetch import MAX_BYTES, USER_AGENT, SourceUnavailable, read_public_resource


async def _render(url: str, fresh: bool) -> str:
    # Crawl4AI exposes Chromium sandboxing as a process setting.
    os.environ.setdefault("CRAWL4AI_CHROMIUM_SANDBOX", "true")
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    from crawl4ai import AsyncWebCrawler, BrowserConfig, CacheMode, CrawlerRunConfig

    document = await asyncio.to_thread(read_public_resource, url, fresh=fresh)
    document_url = str(HttpUrl(urldefrag(document.url).url))
    if document.status != 200 or document.headers.get("content-type", "").split(";")[0].strip().lower() not in {
        "text/html", "application/xhtml+xml",
    }:
        raise SourceUnavailable("The publisher did not return an HTML article.")

    served_document = False
    requests = 0

    async def serve(route):
        nonlocal served_document, requests
        request = route.request
        if request.method != "GET":
            return await route.abort()
        if request.resource_type == "document":
            if served_document or request.url != document_url:
                return await route.abort()
            resource = document
            served_document = True
        elif request.resource_type in {"script", "stylesheet", "xhr", "fetch"} and requests < 40:
            requests += 1
            try:
                resource = await asyncio.to_thread(read_public_resource, request.url, fresh=fresh)
            except SourceUnavailable:
                return await route.abort()
            # Never serve another origin's response as though the requesting origin sent it.
            first, last = urlsplit(request.url), urlsplit(resource.url)
            if (first.scheme, first.netloc) != (last.scheme, last.netloc):
                return await route.abort()
        else:
            return await route.abort()
        headers = {k: v for k, v in resource.headers.items() if k != "location"}
        await route.fulfill(status=resource.status, headers=headers, body=resource.body)

    async def guard(page, context, **kwargs):
        await context.set_offline(True)
        await context.route("**/*", serve)
        return page

    browser = BrowserConfig(headless=True, verbose=False, user_agent=USER_AGENT, ignore_https_errors=False,
                            extra_args=["--proxy-server=http://127.0.0.1:9",
                                        "--proxy-bypass-list=<-loopback>",
                                        "--force-webrtc-ip-handling-policy=disable_non_proxied_udp"])
    config = CrawlerRunConfig(cache_mode=CacheMode.BYPASS, verbose=False, page_timeout=15000,
                              wait_until="networkidle", delay_before_return_html=0.5)
    async with AsyncWebCrawler(config=browser) as crawler:
        crawler.crawler_strategy.set_hook("on_page_context_created", guard)
        result = await crawler.arun(document_url, config=config)
    if (not served_document or not result.success or result.status_code != 200
            or (result.redirected_url and result.redirected_url != document_url)
            or not result.html or len(result.html.encode("utf-8")) > MAX_BYTES):
        raise SourceUnavailable("Crawl4AI did not return a usable article page.")
    text = trafilatura.extract(result.html, url=document.url, include_comments=False, favor_precision=True)
    if not text or not text.strip():
        raise SourceUnavailable("No article text in the rendered page.")
    return text


def rendered_article_text(url: str, *, fresh: bool) -> str:
    try:
        return asyncio.run(asyncio.wait_for(_render(url, fresh), timeout=45))
    except SourceUnavailable:
        raise
    except ImportError as exc:
        raise SourceUnavailable("Crawl4AI or its browser dependencies are unavailable.") from exc
    except Exception as exc:
        # Browser launch, navigation and extraction failures are local to this feed entry.
        raise SourceUnavailable(f"Crawl4AI rendering failed ({type(exc).__name__}).") from exc
