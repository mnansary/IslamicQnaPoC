"""Shamela.ws online book reader spider.

Uses the public AJAX endpoint:
  https://shamela.ws/ajax/pageContent/<book_id>/<page_id>
Each response gives the page HTML (`nass`), page number, optional title,
and `nextId` for pagination.
"""

from __future__ import annotations

import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path

from bs4 import BeautifulSoup
from loguru import logger

from islamic_qna_poc.config import SourceConfig, settings
from islamic_qna_poc.core.fetcher import Fetcher
from islamic_qna_poc.core.parser import BaseSpider, clean_text
from islamic_qna_poc.models import ContentType, SourceRecord, SourceTier, SpiderResult


class ShamelaSpider(BaseSpider):
    source_id = "shamela"  # overridden per instance from source_config

    def __init__(self, source_config: SourceConfig, fetcher=None) -> None:
        self.source_id = source_config.source_id
        super().__init__(source_config, fetcher)
        m = re.search(r"/book/(\d+)", source_config.start_url)
        if not m:
            raise ValueError(f"Could not extract book_id from {source_config.start_url}")
        self.book_id = m.group(1)
        self.api_base = f"https://shamela.ws/ajax/pageContent/{self.book_id}"
        self.reader_base = f"https://shamela.ws/book/{self.book_id}"
        max_pages_env = os.environ.get("SHAMELA_MAX_PAGES", "")
        self.max_pages = int(max_pages_env) if max_pages_env else None
        # Use a dedicated fetcher with the Shamela-specific delay.
        if fetcher is None:
            self.fetcher = Fetcher(
                use_playwright=False,
                delay_seconds=settings.shamela_delay_seconds,
            )
        self.raw_book_dir = settings.raw_cache_dir / "shamela" / self.book_id
        self.raw_book_dir.mkdir(parents=True, exist_ok=True)

    def discover(self) -> list[str]:
        """Return the first API URL; pagination follows nextId at parse time."""
        return [f"{self.api_base}/1"]

    def _save_raw_api_response(self, page_id: int | str, data: dict) -> Path:
        path = self.raw_book_dir / f"page_{page_id}.json"
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def _fetch_page(self, page_id: int | str) -> dict | None:
        url = f"{self.api_base}/{page_id}"
        content, _ = self.fetcher.fetch(url)
        try:
            data = json.loads(content.decode("utf-8"))
            self._save_raw_api_response(page_id, data)
            return data
        except Exception as exc:
            logger.warning("Shamela book {book} page {page} JSON error: {exc}",
                           book=self.book_id, page=page_id, exc=exc)
            return None

    def parse(self, raw: bytes, url: str) -> SpiderResult:
        """Parse a single API response and follow nextId to fetch all pages."""
        result = SpiderResult()
        data = json.loads(raw.decode("utf-8"))
        pages_parsed = 0
        # Save the first page response as well.
        self._save_raw_api_response(data.get("pageId") or data.get("pageNum") or 1, data)
        while data is not None:
            if self.max_pages is not None and pages_parsed >= self.max_pages:
                logger.info(
                    "Shamela book {book}: reached max_pages cap {max_pages}",
                    book=self.book_id,
                    max_pages=self.max_pages,
                )
                break
            record = self._parse_page_data(data)
            if record:
                result.records.append(record)
            pages_parsed += 1
            next_id = data.get("nextId")
            if not next_id:
                break
            data = self._fetch_page(next_id)
        logger.info(
            "Shamela book {book}: parsed {count} pages",
            book=self.book_id,
            count=len(result.records),
        )
        return result

    def _parse_page_data(self, data: dict) -> SourceRecord | None:
        nass = data.get("nass", "")
        page_num = data.get("pageNum") or data.get("pageId") or 0
        title = clean_text(data.get("title") or "")
        soup = BeautifulSoup(nass, "lxml")

        # Remove copy buttons
        for btn in soup.find_all("a", class_="btn_tag"):
            btn.decompose()

        # Extract headings for section metadata
        headings: list[str] = []
        for level in ["h1", "h2", "h3", "h4"]:
            for tag in soup.find_all(level):
                text = clean_text(tag.get_text())
                if text and text not in headings:
                    headings.append(text)

        content = clean_text(soup.get_text(separator="\n"))
        if not content:
            return None

        # If the page has a clear heading and no explicit title, use it
        if not title and headings:
            title = headings[0]

        page_url = f"{self.reader_base}/{page_num}"
        canonical_question = title if title else f"صفحة {page_num} من كتاب {self.book_id}"

        return SourceRecord(
            record_id=self.make_record_id(page_url, fragment=f"page{page_num}"),
            source_id=self.source_id,
            source_type="html_book",
            source_tier=SourceTier.A if "encyclopedia" in self.source_config.notes else SourceTier.B,
            language="ar",
            canonical_question=canonical_question,
            title=title or f"صفحة {page_num}",
            content=content,
            content_type=ContentType.SECTION,
            url=page_url,
            book_id=self.book_id,
            page_number=int(page_num) if page_num else None,
            chapter=headings[0] if headings else "",
            section_headings=headings,
            authors=[],
            tags=["shamela", self.book_id],
            ingestion_metadata=self.make_metadata(
                url=page_url,
                fetched_at=datetime.now(UTC),
                notes=["shamela_ajax"],
            ),
        )
