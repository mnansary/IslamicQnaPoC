"""Call-to-Monotheism.com refutation spider.

Site: https://www.call-to-monotheism.com/refutations_
Static HTML site with category index pages and article pages.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from loguru import logger

from islamic_qna_poc.config import SourceConfig
from islamic_qna_poc.core.parser import BaseSpider, clean_text
from islamic_qna_poc.models import ContentType, SourceRecord, SourceTier, SpiderResult


class CallToMonotheismSpider(BaseSpider):
    source_id = "calltomonotheism"

    def __init__(self, source_config: SourceConfig, fetcher=None) -> None:
        super().__init__(source_config, fetcher)
        self.base_url = "https://www.call-to-monotheism.com"

    def _normalize(self, url: str) -> str:
        parsed = urlparse(url)
        netloc = parsed.netloc.replace("www.", "")
        if netloc != "call-to-monotheism.com":
            return ""
        return f"https://www.call-to-monotheism.com{parsed.path}"

    def _is_category_url(self, path: str) -> bool:
        first = path.strip("/").split("/")[0]
        return first.startswith("refuting_")

    def _is_article_url(self, path: str) -> bool:
        first = path.strip("/").split("/")[0]
        if not first or first.startswith("refuting_"):
            return False
        excluded = {
            "home",
            "what_s_new_",
            "christianity",
            "refutations_",
            "contact_me",
            "search",
            "inc",
        }
        return first not in excluded

    def discover(self) -> list[str]:
        to_visit: list[str] = [self.source_config.start_url]
        visited: set[str] = set()
        categories: set[str] = set()
        articles: set[str] = set()

        while to_visit and len(visited) < 200:
            url = to_visit.pop(0)
            norm = self._normalize(url)
            if not norm or norm in visited:
                continue
            visited.add(norm)
            try:
                content, _ = self.fetcher.fetch(norm)
            except Exception as exc:
                logger.warning("Failed {url}: {exc}", url=norm, exc=exc)
                continue
            soup = BeautifulSoup(content, "lxml")
            for a in soup.find_all("a", href=True):
                href = self._normalize(urljoin(self.base_url, a["href"]))
                if not href:
                    continue
                path = urlparse(href).path
                if self._is_category_url(path):
                    categories.add(href)
                elif self._is_article_url(path):
                    articles.add(href)
            # Add categories to visit
            for cat in list(categories):
                if cat not in visited and cat not in to_visit:
                    to_visit.append(cat)

        discovered = sorted(articles)
        logger.info(
            "CallToMonotheism discovered {articles} articles from {cats} categories",
            articles=len(discovered),
            cats=len(categories),
        )
        return discovered

    def parse(self, raw: bytes, url: str) -> SpiderResult:
        soup = BeautifulSoup(raw, "lxml")
        result = SpiderResult()

        title = clean_text(soup.title.get_text()) if soup.title else ""
        # Try to find a better title from the first large heading
        for font in soup.find_all("font", size=re.compile(r"5|6|4")):
            text = clean_text(font.get_text())
            if text and len(text) < 200:
                title = text
                break

        if not title:
            result.errors.append({"url": url, "error": "Missing title"})
            return result

        content_div = soup.find("div", class_="esbModtx")
        if not content_div:
            # fall back to the main content cell
            td = soup.find("td", attrs={"valign": "top", "width": "99%"})
            content_div = td

        content = ""
        image_count = 0
        image_alt_text: list[str] = []
        if content_div:
            for img in content_div.find_all("img"):
                image_count += 1
                alt = img.get("alt", "")
                if alt:
                    image_alt_text.append(alt)
            content = clean_text(content_div.get_text(separator="\n"))

        record = SourceRecord(
            record_id=self.make_record_id(url),
            source_id=self.source_id,
            source_type="website_qa",
            source_tier=SourceTier.B,
            language="en",
            canonical_question=title,
            title=title,
            content=content,
            content_type=ContentType.ARTICLE,
            url=url,
            tags=["refutation"],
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
