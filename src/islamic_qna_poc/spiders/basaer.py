"""Basaer static HTML book spider.

Site: https://basaer.shuounislamiya.org/index.html
Structure: 3 parts (part1, part2, part3), each with qN.html pages.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from loguru import logger

from islamic_qna_poc.config import SourceConfig
from islamic_qna_poc.core.parser import BaseSpider, clean_text
from islamic_qna_poc.models import ContentType, SourceRecord, SourceTier, SpiderResult


class BasaerSpider(BaseSpider):
    source_id = "basaer"

    def __init__(self, source_config: SourceConfig, fetcher=None) -> None:
        super().__init__(source_config, fetcher)
        self.base_url = "https://basaer.shuounislamiya.org/"

    def discover(self) -> list[str]:
        """Find all question pages from the index."""
        index_url = self.source_config.start_url
        content, _meta = self.fetcher.fetch(index_url)
        soup = BeautifulSoup(content, "lxml")
        links: set[str] = set()
        # Main index links (some parts use pages/partN/qN.html, others pages/partN/chN/qN.html)
        for tag in soup.find_all(True):
            for attr in ("href", "data-href"):
                href = tag.get(attr)
                if href and re.search(r"pages/part\d+/(?:ch\d+/)?q\d+\.html", href):
                    links.add(urljoin(self.base_url, href))
        # Also fetch each part index to be thorough
        for part in [1, 2, 3]:
            part_url = urljoin(self.base_url, f"pages/part{part}/index.html")
            try:
                part_content, _ = self.fetcher.fetch(part_url)
                part_soup = BeautifulSoup(part_content, "lxml")
                for a in part_soup.find_all("a", href=True):
                    href = a["href"]
                    if re.search(r"pages/part\d+/(?:ch\d+/)?q\d+\.html", href):
                        links.add(urljoin(self.base_url, href))
            except Exception as exc:
                logger.warning("Failed to fetch part index {part}: {exc}", part=part, exc=exc)
        discovered = sorted(links, key=lambda u: (len(u), u))
        logger.info("Basaer discovered {count} question pages", count=len(discovered))
        return discovered

    def parse(self, raw: bytes | Path, url: str) -> SpiderResult:
        soup = BeautifulSoup(raw, "lxml") if isinstance(raw, bytes) else BeautifulSoup(
            Path(raw).read_bytes(), "lxml"
        )
        result = SpiderResult()

        title_tag = soup.find("h1", class_="article-title")
        title = clean_text(title_tag.get_text()) if title_tag else ""
        if not title:
            result.errors.append({"url": url, "error": "Missing article title"})
            return result

        num_tag = soup.find("div", class_="article-number")
        question_number = None
        if num_tag:
            m = re.search(r"\d+", num_tag.get_text())
            if m:
                question_number = int(m.group())

        breadcrumb = soup.find("div", class_="article-breadcrumb")
        chapter = ""
        section_headings: list[str] = []
        if breadcrumb:
            parts = [clean_text(a.get_text()) for a in breadcrumb.find_all("a")]
            if parts:
                chapter = parts[-1]
                section_headings = parts[1:]

        content_div = soup.find("div", class_="article-content")
        content = ""
        image_count = 0
        image_alt_text: list[str] = []
        if content_div:
            for fig in content_div.find_all("figure"):
                img = fig.find("img")
                if img:
                    image_count += 1
                    alt = img.get("alt", "")
                    if alt:
                        image_alt_text.append(alt)
            content = clean_text(content_div.get_text(separator="\n"))

        footnotes = ""
        footnotes_div = soup.find("div", class_="footnotes-section")
        if footnotes_div:
            footnotes = clean_text(footnotes_div.get_text(separator="\n"))

        full_content = content
        if footnotes:
            full_content += "\n\nالمراجع:\n" + footnotes

        record = SourceRecord(
            record_id=self.make_record_id(url),
            source_id=self.source_id,
            source_type="website_qa",
            source_tier=SourceTier.A,
            language="ar",
            canonical_question=title,
            title=title,
            content=full_content,
            content_type=ContentType.ANSWER,
            url=url,
            page_number=question_number,
            chapter=chapter,
            section_headings=section_headings,
            authors=["د. هيثم طلعت"],
            tags=["بصائر", chapter],
            contains_image=image_count > 0,
            image_count=image_count,
            image_alt_text=image_alt_text,
            ingestion_metadata=self.make_metadata(
                url=url,
                fetched_at=datetime.now(UTC),
                notes=[f"question_number={question_number}"],
            ),
        )
        result.records.append(record)
        return result
