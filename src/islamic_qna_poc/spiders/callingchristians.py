"""CallingChristians.com FAQ spider.

Site: https://callingchristians.com/faqs/
WordPress archive where each post answers one FAQ.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from loguru import logger

from islamic_qna_poc.config import SourceConfig
from islamic_qna_poc.core.parser import BaseSpider, clean_text
from islamic_qna_poc.models import ContentType, ReviewStatus, SourceRecord, SourceTier, SpiderResult


class CallingChristiansSpider(BaseSpider):
    source_id = "callingchristians"

    def __init__(self, source_config: SourceConfig, fetcher=None) -> None:
        super().__init__(source_config, fetcher)
        self.base_url = "https://callingchristians.com"

    def _is_post_url(self, url: str) -> bool:
        parsed = urlparse(url)
        if parsed.netloc not in ("callingchristians.com", "www.callingchristians.com"):
            return False
        path = parsed.path.strip("/")
        if not path:
            return False
        # Date-based posts: /YYYY/MM/DD/slug/
        return bool(re.match(r"\d{4}/\d{2}/\d{2}/", path))

    def discover(self) -> list[str]:
        urls: list[str] = [self.source_config.start_url]
        found: set[str] = set()
        page = 1
        while urls and page <= 50:
            url = urls.pop(0)
            try:
                content, _ = self.fetcher.fetch(url)
            except Exception as exc:
                logger.warning("Failed to fetch archive {url}: {exc}", url=url, exc=exc)
                break
            soup = BeautifulSoup(content, "lxml")
            for a in soup.find_all("a", href=True):
                href = urljoin(self.base_url, a["href"])
                if self._is_post_url(href):
                    found.add(href.rstrip("/") + "/")
            # pagination
            next_link = soup.find("a", class_=re.compile(r"next"))
            if next_link and next_link.get("href"):
                next_url = urljoin(self.base_url, next_link["href"])
                if next_url not in urls:
                    urls.append(next_url)
            page += 1
        discovered = sorted(found)
        logger.info("CallingChristians discovered {count} posts", count=len(discovered))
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
        author_span = soup.find("span", class_="author vcard")
        if author_span:
            author = clean_text(author_span.get_text())

        body = (
            soup.find("div", class_="entry clearfix")
            or soup.find("article")
            or soup.find("div", class_="entry-content")
        )
        content = ""
        image_count = 0
        image_alt_text: list[str] = []
        if body:
            # Drop sharing/rating blocks
            for cls in ("sharedaddy", "cs-rating", "jp-post-flair", "postinfo", "comments-area"):
                for el in body.find_all(class_=cls):
                    el.decompose()
            for img in body.find_all("img"):
                image_count += 1
                alt = img.get("alt", "")
                if alt:
                    image_alt_text.append(alt)
            content = clean_text(body.get_text(separator="\n"))

        # Detect image-only / very short answers
        text_tokens = len(content.split())
        review_status = ReviewStatus.AUTO
        if image_count > 0 and text_tokens < 30:
            review_status = ReviewStatus.EXCLUDED

        record = SourceRecord(
            record_id=self.make_record_id(url),
            source_id=self.source_id,
            source_type="website_qa",
            source_tier=SourceTier.B,
            language="en",
            canonical_question=title,
            title=title,
            content=content,
            content_type=ContentType.ANSWER,
            url=url,
            authors=[author] if author else [],
            tags=["faq"],
            contains_image=image_count > 0,
            image_count=image_count,
            image_alt_text=image_alt_text,
            review_status=review_status,
            ingestion_metadata=self.make_metadata(
                url=url,
                fetched_at=datetime.now(UTC),
                notes=[f"text_tokens={text_tokens}"],
            ),
        )
        result.records.append(record)
        return result
