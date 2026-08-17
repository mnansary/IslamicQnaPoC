"""Unit tests for the normalizer / deduplication pipeline."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from islamic_qna_poc.core.normalizer import Normalizer
from islamic_qna_poc.models import ContentType, IngestionMetadata, SourceRecord, SourceTier


def _make_record(record_id: str, content: str, source_id: str = "test") -> SourceRecord:
    return SourceRecord(
        record_id=record_id,
        source_id=source_id,
        source_type="website_qa",
        source_tier=SourceTier.A,
        language="ar",
        canonical_question="test question",
        title="test title",
        content=content,
        content_type=ContentType.ANSWER,
        url=f"https://example.com/{record_id}",
        ingestion_metadata=IngestionMetadata(
            spider="test",
            fetched_at=datetime.now(UTC),
        ),
    )


def test_normalizer_drops_duplicates(tmp_path: Path) -> None:
    parsed_dir = tmp_path / "parsed"
    parsed_dir.mkdir()
    out_dir = tmp_path / "normalized"

    # Same source + same URL + same content should be deduplicated.
    rec1 = _make_record("a", "same content")
    rec2 = _make_record("b", "same content")
    rec3 = _make_record("c", "different content")

    source_file = parsed_dir / "test.jsonl"
    source_file.write_text(
        rec1.model_dump_json() + "\n" + rec2.model_dump_json() + "\n" + rec3.model_dump_json() + "\n",
        encoding="utf-8",
    )

    normalizer = Normalizer(parsed_dir=parsed_dir, output_dir=out_dir)
    output_path = normalizer.run()

    report = json.loads((out_dir / "normalization_report.json").read_text(encoding="utf-8"))
    # Same content from different URLs is intentionally kept, so only identical
    # (source_id, url, content) duplicates are dropped.
    assert report["kept_records"] == 3
    assert report["dropped_duplicates"] == 0

    assert output_path.exists()
    lines = output_path.read_text(encoding="utf-8").strip().split("\n")
    assert len(lines) == 3


def test_normalizer_drops_exact_source_url_duplicates(tmp_path: Path) -> None:
    parsed_dir = tmp_path / "parsed"
    parsed_dir.mkdir()
    out_dir = tmp_path / "normalized"

    rec1 = _make_record("x", "same content")
    rec2 = _make_record("y", "same content")
    # Force both to have the same URL.
    rec2.url = rec1.url

    source_file = parsed_dir / "test.jsonl"
    source_file.write_text(
        rec1.model_dump_json() + "\n" + rec2.model_dump_json() + "\n",
        encoding="utf-8",
    )

    normalizer = Normalizer(parsed_dir=parsed_dir, output_dir=out_dir)
    normalizer.run()

    report = json.loads((out_dir / "normalization_report.json").read_text(encoding="utf-8"))
    assert report["kept_records"] == 1
    assert report["dropped_duplicates"] == 1
