#!/usr/bin/env python3
"""Crawl all books listed in data/generated/shamela_selected.json.

This script dynamically registers a ShamelaSpider source for each book ID in the
selection file, then runs it. Records are saved to data/parsed/shamela_<id>.jsonl.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from loguru import logger

from islamic_qna_poc.config import SOURCE_REGISTRY, SourceConfig, settings
from islamic_qna_poc.core.parser import BaseSpider
from islamic_qna_poc.models import SpiderResult
from islamic_qna_poc.spiders import REGISTRY
from islamic_qna_poc.spiders.shamela import ShamelaSpider

DEFAULT_SELECTED_PATH = settings.generated_dir / "shamela_selected.json"


def _register_book(book_id: str) -> str:
    source_id = f"shamela_{book_id}"
    if source_id in SOURCE_REGISTRY:
        return source_id
    SOURCE_REGISTRY[source_id] = SourceConfig(
        source_id=source_id,
        source_type="html_book",
        tier="B",
        start_url=f"https://shamela.ws/book/{book_id}/1",
        language="ar",
        delay_seconds=settings.shamela_delay_seconds,
        slow_mode_delay_seconds=3.0,
        notes="Selected from Shamela catalog.",
    )
    REGISTRY[source_id] = ShamelaSpider
    return source_id


def _write_result(result: SpiderResult, source_id: str) -> None:
    parsed_dir = settings.parsed_dir
    parsed_dir.mkdir(parents=True, exist_ok=True)
    out_path = parsed_dir / f"{source_id}.jsonl"
    err_path = parsed_dir / f"{source_id}_errors.jsonl"
    with (
        out_path.open("a", encoding="utf-8") as out,
        err_path.open("a", encoding="utf-8") as err,
    ):
        for record in result.records:
            out.write(record.model_dump_json(ensure_ascii=False) + "\n")
        for error in result.errors:
            err.write(json.dumps(error, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Crawl selected Shamela books")
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Max books to crawl from the selection",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Skip books already present in parsed output",
    )
    parser.add_argument(
        "--slow",
        action="store_true",
        help="Use slow-mode delays",
    )
    parser.add_argument(
        "--input",
        dest="input_path",
        default=str(DEFAULT_SELECTED_PATH),
        help="Path to the JSON file with selected books",
    )
    args = parser.parse_args()

    if args.slow:
        settings.slow_mode = True

    selected_path = Path(args.input_path)
    selected = json.loads(selected_path.read_text(encoding="utf-8"))
    if args.limit:
        selected = selected[:args.limit]

    completed: set[str] = set()
    if args.resume:
        for path in sorted(settings.parsed_dir.glob("shamela_*.jsonl")):
            if path.name.endswith("_errors.jsonl") or path.name.endswith("_discovered.jsonl"):
                continue
            completed.add(path.stem)

    for idx, book in enumerate(selected, start=1):
        book_id = str(book["id"])
        source_id = _register_book(book_id)
        if source_id in completed:
            logger.info("[{idx}/{total}] Skipping {source_id} (already parsed)", idx=idx, total=len(selected), source_id=source_id)
            continue

        logger.info("[{idx}/{total}] Crawling {source_id}: {title}", idx=idx, total=len(selected), source_id=source_id, title=book.get("title", ""))
        try:
            spider = BaseSpider.from_registry(source_id)
            result = spider.run()
            _write_result(result, source_id)
            logger.info("{source_id}: {records} records, {errors} errors", source_id=source_id, records=len(result.records), errors=len(result.errors))
        except Exception as exc:
            logger.error("{source_id} failed: {exc}", source_id=source_id, exc=exc)


if __name__ == "__main__":
    main()
