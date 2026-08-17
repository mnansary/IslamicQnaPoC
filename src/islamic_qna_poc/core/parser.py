"""Base spider / parser class."""

from __future__ import annotations

import json
import re
import uuid
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

from islamic_qna_poc.config import SourceConfig, settings
from islamic_qna_poc.core.fetcher import Fetcher
from islamic_qna_poc.models import (
    Audience,
    IngestionMetadata,
    ObjectionType,
    ReviewStatus,
    SourceRecord,
    SpiderResult,
)


class BaseSpider(ABC):
    """Abstract base class for all source spiders."""

    source_id: str
    source_config: SourceConfig

    def __init__(self, source_config: SourceConfig, fetcher: Fetcher | None = None) -> None:
        self.source_config = source_config
        self.fetcher = fetcher or Fetcher(
            use_playwright=source_config.use_playwright,
            delay_seconds=source_config.effective_delay_seconds,
        )
        self.parsed_dir = settings.parsed_dir
        self.parsed_dir.mkdir(parents=True, exist_ok=True)
        self.raw_source_dir = settings.raw_cache_dir / self.source_id
        self.raw_source_dir.mkdir(parents=True, exist_ok=True)

    @abstractmethod
    def discover(self) -> list[str]:
        """Return a list of URLs / file paths to parse."""
        raise NotImplementedError

    @abstractmethod
    def parse(self, raw: bytes | Path, url: str) -> SpiderResult:
        """Parse a single raw document into records."""
        raise NotImplementedError

    def make_record_id(self, url: str, fragment: str = "") -> str:
        namespace = uuid.NAMESPACE_DNS
        return str(uuid.uuid5(namespace, f"{self.source_id}:{url}:{fragment}"))

    def make_metadata(
        self,
        url: str,
        fetched_at: datetime,
        raw_path: str | None = None,
        notes: list[str] | None = None,
    ) -> IngestionMetadata:
        return IngestionMetadata(
            spider=self.source_id,
            fetched_at=fetched_at,
            source_url=url,
            raw_path=raw_path,
            parser_notes=notes or [],
        )

    def _discovered_path(self) -> Path:
        return self.parsed_dir / f"{self.source_id}_discovered.jsonl"

    def _progress_path(self) -> Path:
        return self.parsed_dir / f"{self.source_id}_progress.json"

    def _load_progress(self) -> set[str]:
        """Return URLs already saved in the parsed output."""
        progress: set[str] = set()
        parsed_path = self.parsed_dir / f"{self.source_id}.jsonl"
        if parsed_path.exists():
            with parsed_path.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        url = data.get("url")
                        if url:
                            progress.add(str(url))
                    except Exception:
                        continue
        return progress

    def _save_discovered(self, urls: list[str]) -> None:
        path = self._discovered_path()
        with path.open("w", encoding="utf-8") as f:
            for url in urls:
                f.write(json.dumps({"url": url}, ensure_ascii=False) + "\n")

    def _save_progress(self, completed: int, last_url: str | None = None) -> None:
        path = self._progress_path()
        data = {
            "source_id": self.source_id,
            "completed": completed,
            "last_url": last_url,
            "updated_at": datetime.now(UTC).isoformat(),
        }
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def _raw_path_for(self, url: str, ext: str = ".html") -> Path:
        """Deterministic path for saving raw content of a URL."""
        safe = re.sub(r"[^a-zA-Z0-9_-]", "_", url.split("/")[-1] or "index")[:80]
        key = uuid.uuid5(uuid.NAMESPACE_DNS, url).hex[:12]
        return self.raw_source_dir / f"{safe}_{key}{ext}"

    def _save_raw(self, url: str, content: bytes, ext: str = ".html") -> str:
        path = self._raw_path_for(url, ext)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return str(path)

    def _enrich_record(self, record: SourceRecord) -> SourceRecord:
        """Populate heuristic fields that spiders may leave empty."""
        if not record.source_tier:
            record.source_tier = self.source_config.tier

        text = f"{record.title or ''} {record.canonical_question or ''} {record.content or ''}".lower()

        if not record.audience:
            skeptic_markers = [
                "why", "what is the evidence", "contradiction", "attack", "objection",
                "critique", "criticism", "problem with", "refutation", "myth",
            ]
            if any(m in text for m in skeptic_markers):
                record.audience = Audience.EXTERNAL_SKEPTIC
            else:
                record.audience = Audience.INTERNAL_MUSLIM

        if not record.objection_type:
            types: list[ObjectionType] = []
            if any(m in text for m in ["contradiction", "error", "mistake", "inconsistent"]):
                types.append(ObjectionType.LOGICAL)
            if any(m in text for m in ["history", "historical", "manuscript", "transmission"]):
                types.append(ObjectionType.HISTORICAL)
            if any(m in text for m in ["moral", "ethic", "evil", "kill", "slave"]):
                types.append(ObjectionType.MORAL)
            if any(m in text for m in ["science", "scientific", "evolution", "big bang", "embryology"]):
                types.append(ObjectionType.SCIENTIFIC)
            if any(m in text for m in ["quran", "hadith", "verse", "narration", "text"]):
                types.append(ObjectionType.TEXTUAL)
            if record.objection_type is None:
                record.objection_type = types

        # Image-only answers should be excluded pending review.
        if record.contains_image and len(record.content or "") < 200:
            record.review_status = ReviewStatus.EXCLUDED

        return record

    def discover_and_save(self) -> list[str]:
        """Run discovery and persist the URL list."""
        urls = self.discover()
        self._save_discovered(urls)
        return urls

    def run(
        self,
        *,
        limit: int | None = None,
        resume: bool = False,
    ) -> SpiderResult:
        """Discover, fetch, and parse records for this source.

        Args:
            limit: Maximum number of URLs to process.
            resume: Skip URLs already present in the parsed JSONL output.
        """
        urls = self.discover()
        self._save_discovered(urls)
        if limit:
            urls = urls[:limit]

        completed_urls: set[str] = set()
        if resume:
            completed_urls = self._load_progress()
            skipped = [u for u in urls if u in completed_urls]
            urls = [u for u in urls if u not in completed_urls]
            if skipped:
                logger.info(
                    "Resuming {source}: skipping {count} already-parsed URLs",
                    source=self.source_id,
                    count=len(skipped),
                )

        result = SpiderResult(discovered=urls)
        completed_count = 0
        for idx, url in enumerate(urls, start=1):
            try:
                logger.info(
                    "[{idx}/{total}] Fetching {url}",
                    idx=idx,
                    total=len(urls),
                    url=url,
                )
                fetched_at = datetime.now(UTC)
                content, meta = self.fetcher.fetch(url)
                raw_path = self._save_raw(url, content)
                meta["raw_path"] = raw_path
                parsed = self.parse(content, url)
                for record in parsed.records:
                    record.ingestion_metadata.raw_path = raw_path
                    record.ingestion_metadata.fetched_at = fetched_at
                    self._enrich_record(record)
                result.records.extend(parsed.records)
                result.errors.extend(parsed.errors)
                completed_count += 1
                self._save_progress(completed_count, url)
            except Exception as exc:
                logger.error("Failed to parse {url}: {exc}", url=url, exc=exc)
                result.errors.append({"url": url, "error": str(exc)})
        return result

    @classmethod
    def from_registry(cls, source_id: str) -> BaseSpider:
        from islamic_qna_poc.config import SOURCE_REGISTRY
        from islamic_qna_poc.spiders import REGISTRY  # noqa: F401

        config = SOURCE_REGISTRY[source_id]
        spider_cls = REGISTRY[source_id]
        return spider_cls(config)


def clean_text(text: str) -> str:
    """Normalize whitespace and strip common boilerplate."""
    if not text:
        return ""
    lines = [line.strip() for line in text.splitlines()]
    lines = [line for line in lines if line]
    return "\n".join(lines)


def extract_text_length(records: list[SourceRecord]) -> int:
    return sum(len(r.content) for r in records)
