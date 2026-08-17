#!/usr/bin/env python3
"""Download the full Shamela.ws book catalog and save it as JSON.

Endpoint discovered in the site's JavaScript:
  https://shamela.ws/ajax/books/

Returns {"results": {"items": [{"id": "...", "text": "..."}, ...]}}
"""

from __future__ import annotations

import json

import httpx
from loguru import logger

from islamic_qna_poc.config import settings

CATALOG_URL = "https://shamela.ws/ajax/books/"
OUTPUT_PATH = settings.generated_dir / "shamela_catalog.json"


def fetch_catalog() -> list[dict[str, str]]:
    logger.info("Fetching Shamela catalog from {url}", url=CATALOG_URL)
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "X-Requested-With": "XMLHttpRequest",
    }
    with httpx.Client(timeout=120, follow_redirects=True, headers=headers) as client:
        resp = client.get(CATALOG_URL)
        resp.raise_for_status()
        data = resp.json()
    items = data.get("results", {}).get("items", [])
    logger.info("Catalog returned {count} items", count=len(items))
    return [{"id": str(item["id"]), "title": str(item["text"]).strip()} for item in items]


def main() -> None:
    settings.generated_dir.mkdir(parents=True, exist_ok=True)
    catalog = fetch_catalog()
    OUTPUT_PATH.write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    logger.info("Saved {count} books to {path}", count=len(catalog), path=OUTPUT_PATH)
    print(f"Saved {len(catalog)} books to {OUTPUT_PATH}")
    print("Sample:")
    for book in catalog[:10]:
        print(f"  {book['id']}: {book['title']}")


if __name__ == "__main__":
    main()
