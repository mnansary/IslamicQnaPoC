"""AlMohaweron.co criticism archive spider.

Site: https://almohaweron.co/criticism/
WordPress archive of Arabic articles.
"""

from __future__ import annotations

from datetime import UTC, datetime
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from loguru import logger

from islamic_qna_poc.config import SourceConfig
from islamic_qna_poc.core.parser import BaseSpider, clean_text
from islamic_qna_poc.models import ContentType, SourceRecord, SourceTier, SpiderResult


class AlmohaweronSpider(BaseSpider):
    source_id = "almohaweron"

    def __init__(self, source_config: SourceConfig, fetcher=None) -> None:
        super().__init__(source_config, fetcher)
        self.base_url = "https://almohaweron.co"

    def _is_article_url(self, url: str) -> bool:
        parsed = urlparse(url)
        if parsed.netloc not in ("almohaweron.co", "www.almohaweron.co"):
            return False
        path = parsed.path.strip("/")
        if not path or path.count("/") != 0:
            return False
        excluded = {
            "criticism",
            "about",
            "contact",
            "category",
            "tag",
            "author",
            "page",
            "feed",
            "wp-content",
        }
        return path.split("/")[0] not in excluded

    def discover(self) -> list[str]:
        found: set[str] = set()
        page = 1
        empty_pages = 0
        while page <= 50 and empty_pages < 2:
            if page == 1:
                url = self.source_config.start_url
            else:
                url = f"{self.base_url}/criticism/page/{page}/"
            try:
                content, _ = self.fetcher.fetch(url)
            except Exception as exc:
                logger.warning("Archive page {page} failed: {exc}", page=page, exc=exc)
                break
            soup = BeautifulSoup(content, "lxml")
            page_links = set()
            for a in soup.find_all("a", href=True):
                href = urljoin(self.base_url, a["href"])
                parsed = urlparse(href)
                href = parsed._replace(fragment="", query="").geturl()
                if self._is_article_url(href):
                    page_links.add(href.rstrip("/") + "/")
            if not page_links:
                empty_pages += 1
            else:
                empty_pages = 0
            found.update(page_links)
            logger.debug("Almohaweron page {page}: {count} links", page=page, count=len(page_links))
            page += 1
        discovered = sorted(found)
        logger.info("Almohaweron discovered {count} articles", count=len(discovered))
        return discovered

    def parse(self, raw: bytes, url: str) -> SpiderResult:
        soup = BeautifulSoup(raw, "lxml")
        result = SpiderResult()

        title = ""
        h1 = soup.find("h1", class_="post-title")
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

        body = soup.find("div", class_="entry-content")
        content = ""
        image_count = 0
        image_alt_text: list[str] = []
        if body:
            for img in body.find_all("img"):
                image_count += 1
                alt = img.get("alt", "")
                if alt:
                    image_alt_text.append(alt)
            content = clean_text(body.get_text(separator="\n"))

        record = SourceRecord(
            record_id=self.make_record_id(url),
            source_id=self.source_id,
            source_type="website_article",
            source_tier=SourceTier.B,
            language="ar",
            canonical_question=title,
            title=title,
            content=content,
            content_type=ContentType.ARTICLE,
            url=url,
            authors=[author] if author else [],
            tags=["criticism"],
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
