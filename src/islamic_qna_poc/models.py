"""Pydantic models for ingestion records."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field, HttpUrl


class SourceTier(StrEnum):
    A = "A"
    B = "B"
    C = "C"


class ContentType(StrEnum):
    QUESTION = "question"
    ANSWER = "answer"
    ARTICLE = "article"
    SECTION = "section"
    CHUNK = "chunk"


class ReviewStatus(StrEnum):
    AUTO = "auto"
    REVIEWED = "reviewed"
    EXCLUDED = "excluded"


class Audience(StrEnum):
    INTERNAL_MUSLIM = "internal_muslim"
    EXTERNAL_SKEPTIC = "external_skeptic"
    MIXED = "mixed"


class ObjectionType(StrEnum):
    LOGICAL = "logical"
    HISTORICAL = "historical"
    MORAL = "moral"
    SCIENTIFIC = "scientific"
    TEXTUAL = "textual"
    EMOTIONAL = "emotional"


class Citation(BaseModel):
    text: str | None = None
    source: str | None = None
    reference: str | None = None
    url: HttpUrl | None = None


class IngestionMetadata(BaseModel):
    spider: str
    spider_version: str = "1"
    fetched_at: datetime
    parsed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    source_url: HttpUrl | str | None = None
    raw_path: str | None = None
    parser_notes: list[str] = Field(default_factory=list)


class SourceRecord(BaseModel):
    record_id: str
    source_id: str
    source_type: Literal[
        "website_article",
        "website_qa",
        "html_book",
        "pdf_book",
        "pdf_rag_chunk",
    ]
    source_tier: SourceTier = SourceTier.B
    language: Literal["ar", "en", "mixed"] | None = None
    canonical_question: str | None = None
    title: str
    content: str
    content_type: ContentType = ContentType.ARTICLE
    url: HttpUrl | str | None = None
    book_id: str | None = None
    page_number: int | None = None
    chapter: str | None = None
    section_headings: list[str] = Field(default_factory=list)
    authors: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    audience: Audience | None = None
    objection_type: list[ObjectionType] | None = None
    citations: list[Citation] = Field(default_factory=list)
    contains_image: bool = False
    image_count: int = 0
    image_alt_text: list[str] = Field(default_factory=list)
    review_status: ReviewStatus = ReviewStatus.AUTO
    ingestion_metadata: IngestionMetadata

    def model_dump_jsonl(self) -> str:
        return self.model_dump_json(ensure_ascii=False)


class SpiderResult(BaseModel):
    records: list[SourceRecord] = Field(default_factory=list)
    errors: list[dict[str, Any]] = Field(default_factory=list)
    discovered: list[str] = Field(default_factory=list)
