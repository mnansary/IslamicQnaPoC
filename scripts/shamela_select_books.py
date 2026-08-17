#!/usr/bin/env python3
"""Filter the full Shamela catalog down to books relevant to the RAG project.

Reads data/generated/shamela_catalog.json and writes
        data/generated/shamela_selected.json.

Default keywords target apologetics, shubuhat, comparative religion, aqeedah,
Qur'an, hadith, and seerah. Override with SHAMELA_KEYWORDS env var as a
comma-separated list, or with --keywords on the command line.
"""

from __future__ import annotations

import argparse
import json
import os

from loguru import logger

from islamic_qna_poc.config import settings

DEFAULT_KEYWORDS = [
    "رد",
    "شبهات",
    "شبهة",
    "كشف",
    "إبطال",
    "استبطال",
    "اعتراض",
    "نقد",
    "إلحاد",
    "ملحد",
    "نصرانية",
    "مسيح",
    "يهود",
    "يهودية",
    "فلسفة",
    "مناظرة",
    "محاورة",
    "حقيقة",
    "دفاع",
    "إثبات",
    "تضليل",
    "الوهابية",
    "التشيع",
    "الصوفية",
]

CATALOG_PATH = settings.generated_dir / "shamela_catalog.json"
SELECTED_PATH = settings.generated_dir / "shamela_selected.json"


def load_keywords(args_keywords: str | None) -> list[str]:
    if args_keywords:
        return [k.strip() for k in args_keywords.split(",") if k.strip()]
    env = os.environ.get("SHAMELA_KEYWORDS")
    if env:
        return [k.strip() for k in env.split(",") if k.strip()]
    return DEFAULT_KEYWORDS


def select_books(catalog: list[dict[str, str]], keywords: list[str]) -> list[dict[str, str]]:
    selected: list[dict[str, str]] = []
    for book in catalog:
        title = book["title"].lower()
        if any(keyword.lower() in title for keyword in keywords):
            selected.append(book)
    return selected


def main() -> None:
    parser = argparse.ArgumentParser(description="Filter Shamela catalog")
    parser.add_argument(
        "--keywords",
        help="Comma-separated Arabic/English keywords to filter titles",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Select every book (use with caution)",
    )
    args = parser.parse_args()

    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    if args.all:
        selected = catalog
    else:
        keywords = load_keywords(args.keywords)
        logger.info("Filtering {total} books with keywords: {keywords}", total=len(catalog), keywords=keywords)
        selected = select_books(catalog, keywords)

    settings.generated_dir.mkdir(parents=True, exist_ok=True)
    SELECTED_PATH.write_text(
        json.dumps(selected, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    logger.info("Selected {count} books -> {path}", count=len(selected), path=SELECTED_PATH)
    print(f"Selected {len(selected)} books -> {SELECTED_PATH}")
    print("First 20 selected:")
    for book in selected[:20]:
        print(f"  {book['id']}: {book['title']}")


if __name__ == "__main__":
    main()
