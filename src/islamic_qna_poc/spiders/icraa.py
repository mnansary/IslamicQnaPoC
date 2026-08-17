"""ICRAA.org article spider.

Site: https://icraa.org/our-articles/
Each article title is usually a claim/question; body is academic prose.
"""

from __future__ import annotations

from datetime import UTC, datetime
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from loguru import logger

from islamic_qna_poc.config import SourceConfig
from islamic_qna_poc.core.parser import BaseSpider, clean_text
from islamic_qna_poc.models import ContentType, SourceRecord, SourceTier, SpiderResult


class IcraaSpider(BaseSpider):
    source_id = "icraa"

    def __init__(self, source_config: SourceConfig, fetcher=None) -> None:
        super().__init__(source_config, fetcher)
        self.base_url = "https://icraa.org"

    def _is_article_url(self, url: str) -> bool:
        parsed = urlparse(url)
        if parsed.netloc not in ("icraa.org", "www.icraa.org"):
            return False
        path = parsed.path.strip("/")
        if not path or path.count("/") != 0:
            return False
        # Exclude utility pages and known non-article slugs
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

    def discover(self) -> list[str]:
        content, _ = self.fetcher.fetch(self.source_config.start_url)
        soup = BeautifulSoup(content, "lxml")
        links: set[str] = set()
        for a in soup.find_all("a", href=True):
            href = urljoin(self.base_url, a["href"])
            if self._is_article_url(href):
                links.add(href.rstrip("/") + "/")
        discovered = sorted(links)
        logger.info("ICRAA discovered {count} articles", count=len(discovered))
        return discovered

    def parse(self, raw: bytes, url: str) -> SpiderResult:
        soup = BeautifulSoup(raw, "lxml")
        result = SpiderResult()

        title = ""
        h1 = soup.find("h1", class_="entry-title")
        if h1:
            title = clean_text(h1.get_text())
        if not title:
            og = soup.find("meta", property="og:title")
            if og:
                title = clean_text(og.get("content", ""))
        if not title:
            result.errors.append({"url": url, "error": "Missing title"})
            return result

        author = ""
        author_meta = soup.find("meta", attrs={"name": "author"})
        if author_meta:
            author = clean_text(author_meta.get("content", ""))

        # Find the Elementor post-content widget, fall back to <main>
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

        # Derive a canonical question from the title if it looks like a question
        canonical = title
        if not title.endswith("?"):
            # Heuristic: titles like "Reality of X" => "What is the reality of X?"
            # Keep as title; upstream generator can improve.
            canonical = title

        # Tags from categories if available
        tags: list[str] = []
        for tag in soup.find_all("a", rel="category tag"):
            tags.append(clean_text(tag.get_text()))

        record = SourceRecord(
            record_id=self.make_record_id(url),
            source_id=self.source_id,
            source_type="website_qa",
            source_tier=SourceTier.A,
            language="en",
            canonical_question=canonical,
            title=title,
            content=content,
            content_type=ContentType.ARTICLE,
            url=url,
            authors=[author] if author else [],
            tags=list(set(tags)),
            contains_image=image_count > 0,
            image_count=image_count,
            image_alt_text=image_alt_text,
            ingestion_metadata=self.make_metadata(
                url=url,
                fetched_at=datetime.now(UTC),
                notes=[],
            ),
        )
        result.records.append(record)
        return result
