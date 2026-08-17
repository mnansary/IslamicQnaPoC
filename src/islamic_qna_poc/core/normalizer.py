"""Normalize and deduplicate parsed records into a unified JSONL."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from islamic_qna_poc.config import settings
from islamic_qna_poc.models import SourceRecord


def _content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _detect_language(text: str) -> str:
    try:
        from langdetect import detect

        lang = detect(text[:1000])
        if lang in ("ar", "en"):
            return lang
        return "mixed"
    except Exception:
        return "mixed"


class Normalizer:
    def __init__(self, parsed_dir: Path | None = None, output_dir: Path | None = None) -> None:
        self.parsed_dir = Path(parsed_dir) if parsed_dir else settings.parsed_dir
        self.output_dir = Path(output_dir) if output_dir else settings.normalized_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _iter_records(self) -> Any:
        for path in sorted(self.parsed_dir.glob("*.jsonl")):
            if path.name.endswith("_errors.jsonl") or path.name.endswith("_discovered.jsonl"):
                continue
            logger.info("Reading {path}", path=path)
            with path.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        yield SourceRecord.model_validate(data), path.name
                    except Exception as exc:
                        logger.warning("Invalid record in {path}: {exc}", path=path, exc=exc)

    def run(self) -> Path:
        seen_hashes: set[tuple[str, str, str]] = set()
        kept = 0
        dropped = 0
        source_counts: Counter[str] = Counter()
        samples: dict[str, list[str]] = {}

        output_path = self.output_dir / "normalized.jsonl"
        report_path = self.output_dir / "normalization_report.json"
        by_source_path = self.output_dir / "normalized_by_source.json"

        with output_path.open("w", encoding="utf-8") as out:
            for record, _source_file in self._iter_records():
                content_hash = _content_hash(record.content)
                dedup_key = (record.source_id, str(record.url), content_hash)
                if dedup_key in seen_hashes:
                    dropped += 1
                    continue
                seen_hashes.add(dedup_key)

                if not record.language:
                    record.language = _detect_language(record.content)  # type: ignore[assignment]

                out.write(record.model_dump_json(ensure_ascii=False) + "\n")
                kept += 1
                source_counts[record.source_id] += 1
                samples.setdefault(record.source_id, []).append(str(record.url))

        by_source = {
            source: {
                "count": count,
                "sample_urls": sample[:5],
            }
            for source, count in sorted(source_counts.items())
            for sample in [samples.get(source, [])]
        }
        by_source_path.write_text(
            json.dumps(by_source, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        report = {
            "generated_at": datetime.now(UTC).isoformat(),
            "kept_records": kept,
            "dropped_duplicates": dropped,
            "by_source": dict(source_counts),
            "output": str(output_path),
            "by_source_detail": str(by_source_path),
        }
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info(
            "Normalization complete: {kept} kept, {dropped} duplicates dropped",
            kept=kept,
            dropped=dropped,
        )
        return output_path
