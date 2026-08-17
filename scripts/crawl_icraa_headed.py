#!/usr/bin/env python3
"""Headed (visible browser) crawler for ICRAA.

Opens https://icraa.org/our-articles/ in a real Chromium window. If a
CAPTCHA/robot challenge appears, the script waits so you can solve it manually.
Once the article list loads, it crawls each article one by one with long delays.
"""

from __future__ import annotations

import argparse
import asyncio
import datetime
import json
import time
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from loguru import logger
from playwright.async_api import async_playwright

from islamic_qna_poc.config import settings
from islamic_qna_poc.core.parser import clean_text
from islamic_qna_poc.models import (
    ContentType,
    IngestionMetadata,
    SourceRecord,
    SourceTier,
    SpiderResult,
)

START_URL = "https://icraa.org/our-articles/"
BASE_URL = "https://icraa.org"
DELAY_SECONDS = 8.0


def _is_article_url(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.netloc not in ("icraa.org", "www.icraa.org"):
        return False
    path = parsed.path.strip("/")
    if not path or path.count("/") != 0:
        return False
    excluded = {
        "our-articles",
        "list-of-articles",
        "downloads",
        "blogs",
        "about-us",
        "contact-us",
        "donate",
        "",
    }
    first = path.split("/")[0]
    return not (first in excluded or first.startswith("wp-"))


def _detect_captcha(html: str) -> bool:
    lower = html.lower()
    return "sgcaptcha" in lower or "robot challenge" in lower or "captcha" in lower


def _record_id(url: str) -> str:
    import uuid

    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"icraa:{url}"))


def _parse_article(html: bytes, url: str) -> SourceRecord | None:
    soup = BeautifulSoup(html, "lxml")
    title = ""
    h1 = soup.find("h1", class_="entry-title")
    if h1:
        title = clean_text(h1.get_text())
    if not title:
        og = soup.find("meta", property="og:title")
        if og:
            title = clean_text(og.get("content", ""))
    if not title:
        return None

    author = ""
    author_meta = soup.find("meta", attrs={"name": "author"})
    if author_meta:
        author = clean_text(author_meta.get("content", ""))

    body_div = soup.find("div", class_="elementor-widget-theme-post-content")
    if not body_div:
        main = soup.find("main")
        body_div = main if main else soup.find("article")

    content = ""
    image_count = 0
    image_alt_text: list[str] = []
    if body_div:
        for img in body_div.find_all("img"):
            image_count += 1
            alt = img.get("alt", "")
            if alt:
                image_alt_text.append(alt)
        content = clean_text(body_div.get_text(separator="\n"))

    tags: list[str] = []
    for tag in soup.find_all("a", rel="category tag"):
        tags.append(clean_text(tag.get_text()))

    return SourceRecord(
        record_id=_record_id(url),
        source_id="icraa",
        source_type="website_qa",
        source_tier=SourceTier.A,
        language="en",
        canonical_question=title,
        title=title,
        content=content,
        content_type=ContentType.ARTICLE,
        url=url,
        authors=[author] if author else [],
        tags=list(set(tags)),
        contains_image=image_count > 0,
        image_count=image_count,
        image_alt_text=image_alt_text,
        ingestion_metadata=IngestionMetadata(
            spider="icraa",
            fetched_at=datetime.datetime.now(datetime.UTC),
            source_url=url,
            parser_notes=["headed"],
        ),
    )


def _write_result(result: SpiderResult) -> None:
    parsed_dir = settings.parsed_dir
    parsed_dir.mkdir(parents=True, exist_ok=True)
    out_path = parsed_dir / "icraa.jsonl"
    err_path = parsed_dir / "icraa_errors.jsonl"
    with (
        out_path.open("a", encoding="utf-8") as out,
        err_path.open("a", encoding="utf-8") as err,
    ):
        for record in result.records:
            out.write(record.model_dump_json(ensure_ascii=False) + "\n")
        for error in result.errors:
            err.write(json.dumps(error, ensure_ascii=False) + "\n")


async def _wait_for_captcha(page, prompt: str, timeout_seconds: int = 300) -> bool:
    """Poll the page until the CAPTCHA disappears or timeout is reached."""
    logger.warning(prompt)
    print("\n" + prompt)
    print(f"Waiting up to {timeout_seconds}s for you to solve it in the browser window...")
    waited = 0
    while waited < timeout_seconds:
        await asyncio.sleep(5)
        waited += 5
        html = await page.content()
        if not _detect_captcha(html):
            print("CAPTCHA cleared, continuing.")
            return True
    return False


async def main(limit: int | None) -> None:
    settings.parsed_dir.mkdir(parents=True, exist_ok=True)
    result = SpiderResult()

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
        )
        page = await context.new_page()
        logger.info("Opening {url} in visible browser", url=START_URL)
        await page.goto(START_URL, wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(3)

        html = await page.content()
        if _detect_captcha(html):
            ok = await _wait_for_captcha(
                page,
                "CAPTCHA/robot challenge detected on ICRAA. Solve it in the browser window.",
            )
            html = await page.content()
            if not ok or _detect_captcha(html):
                logger.error("CAPTCHA still present after wait; aborting")
                return

        # Discover article links
        links: set[str] = set()
        for a in await page.locator("a").all():
            href = await a.get_attribute("href")
            if href:
                full = urljoin(BASE_URL, href)
                if _is_article_url(full):
                    links.add(full.rstrip("/") + "/")

        article_urls = sorted(links)
        logger.info("Discovered {count} ICRAA articles", count=len(article_urls))
        if limit:
            article_urls = article_urls[:limit]

        last_time: dict[str, float] = {}
        for idx, url in enumerate(article_urls, start=1):
            domain = urlparse(url).netloc
            now = time.monotonic()
            elapsed = now - last_time.get(domain, 0.0)
            if elapsed < DELAY_SECONDS:
                await asyncio.sleep(DELAY_SECONDS - elapsed)
            last_time[domain] = time.monotonic()

            logger.info("[{idx}/{total}] Fetching {url}", idx=idx, total=len(article_urls), url=url)
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=60000)
                await asyncio.sleep(2)
                html = await page.content()
                if _detect_captcha(html):
                    ok = await _wait_for_captcha(page, f"CAPTCHA on {url}. Solve it in the browser window.")
                    html = await page.content()
                    if not ok or _detect_captcha(html):
                        result.errors.append({"url": url, "error": "CAPTCHA not solved"})
                        continue

                record = _parse_article(html.encode("utf-8"), url)
                if record:
                    result.records.append(record)
                else:
                    result.errors.append({"url": url, "error": "Could not parse title"})
            except Exception as exc:
                logger.error("Failed {url}: {exc}", url=url, exc=exc)
                result.errors.append({"url": url, "error": str(exc)})

            if idx % 5 == 0:
                _write_result(result)
                result = SpiderResult()

        _write_result(result)
        await browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Headed ICRAA crawler")
    parser.add_argument("--limit", type=int, help="Max articles to crawl")
    args = parser.parse_args()
    asyncio.run(main(args.limit))
