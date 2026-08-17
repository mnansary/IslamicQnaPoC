"""Unit tests for the Basaer spider parser."""

from __future__ import annotations

from pathlib import Path

import pytest

from islamic_qna_poc.config import SourceConfig
from islamic_qna_poc.core.cache import DiskCache
from islamic_qna_poc.core.fetcher import Fetcher
from islamic_qna_poc.models import ContentType
from islamic_qna_poc.spiders.basaer import BasaerSpider


@pytest.fixture
def basaer_spider(tmp_path: Path) -> BasaerSpider:
    config = SourceConfig(
        source_id="basaer",
        source_type="website_qa",
        start_url="https://basaer.shuounislamiya.org/index.html",
        tier="A",
        language="ar",
    )
    return BasaerSpider(config, fetcher=Fetcher(cache=DiskCache(tmp_path / "cache")))


def test_basaer_parse_sample(basaer_spider: BasaerSpider) -> None:
    fixture = Path(__file__).parent.parent / "fixtures" / "basaer_sample.html"
    result = basaer_spider.parse(fixture.read_bytes(), "https://basaer.shuounislamiya.org/pages/part1/q42.html")

    assert len(result.records) == 1
    assert len(result.errors) == 0

    record = result.records[0]
    assert record.source_id == "basaer"
    assert str(record.url) == "https://basaer.shuounislamiya.org/pages/part1/q42.html"
    assert record.canonical_question == "ما حكم صيام يوم عرفة؟"
    assert record.title == "ما حكم صيام يوم عرفة؟"
    assert record.content_type == ContentType.ANSWER
    assert record.page_number == 42
    assert record.chapter == "الصيام"
    assert record.section_headings == ["العبادات", "الصيام"]
    assert record.contains_image is True
    assert record.image_count == 1
    assert record.image_alt_text == ["رسم توضيحي لأيام التشريق"]
    assert "المراجع" in record.content
    assert "رواه مسلم" in record.content
