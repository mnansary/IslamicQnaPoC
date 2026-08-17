# Source: `shamela_*` (Shamela.ws online books)

## Overview

- **Categories:** 3 (HTML encyclopedia Q&A), 5 (argumentative books), 6 (PDF-like
  books for RAG)
- **Language:** Arabic (`ar`)
- **Tier:** A or B depending on the book
- **URL pattern:** https://shamela.ws/book/<book_id>/<page>
- **Source type:** `html_book`
- **Spider file:** `src/islamic_qna_poc/spiders/shamela.py`
- **Catalog helper:** `scripts/shamela_catalog.py`
- **Selection helper:** `scripts/shamela_select_books.py`
- **Bulk crawl helper:** `scripts/shamela_crawl_selected.py`

Shamela.ws hosts thousands of Arabic Islamic books through an online reader.
The reader uses a public AJAX endpoint to fetch page content:

```
https://shamela.ws/ajax/pageContent/<book_id>/<page_id>
```

Each response is JSON with fields such as:

- `nass` — page HTML content
- `pageNum` / `pageId` — page number
- `title` — page title (optional)
- `nextId` — next page ID for pagination

The spider starts at page `1` and follows `nextId` until the book ends.

## Technology / blocking

- Custom online book reader, AJAX API.
- Direct `httpx` requests to the API succeed (no JavaScript required).
- No cookies required for the API.
- Rate limit: default 2 s between AJAX pages, slow mode 3 s.
- Very large books can take hours; use `SHAMELA_MAX_PAGES` to cap during testing.

## Discovery

For a single book spider (`shamela_146418`, `shamela_21506`, etc.) discovery is
trivial: the first API URL is `https://shamela.ws/ajax/pageContent/<book_id>/1`.
Pagination is handled inside `parse()` by following `nextId`.

For bulk crawling:

1. `scripts/shamela_catalog.py` downloads the full catalog:
   `https://shamela.ws/ajax/books/` → `data/generated/shamela_catalog.json`.
2. `scripts/shamela_select_books.py` filters the catalog by Arabic keywords
   (apologetics, shubuhat, comparative religion, etc.) →
   `data/generated/shamela_selected.json`.
3. `scripts/shamela_crawl_selected.py` registers a spider for each selected
   book and crawls them sequentially.

## Parsing

For each API response:

1. Parse `nass` as HTML with BeautifulSoup.
2. Remove copy buttons (`a.btn_tag`).
3. Extract headings `h1`–`h4` for `section_headings` and chapter metadata.
4. Get page text with `clean_text()`.
5. Use `title` from JSON if present, otherwise first heading, otherwise
   "صفحة N".
6. The `canonical_question` is set to the title/heading; future generators may
   turn section headings into questions for argumentative books.

## Output fields

| Field | Value / source |
|---|---|
| `record_id` | UUIDv5 from `shamela_<id>:<reader_url>:page<N>` |
| `source_id` | `shamela_<book_id>` |
| `source_type` | `html_book` |
| `source_tier` | `A` for encyclopedia Q&A, `B` for argumentative books |
| `language` | `ar` |
| `title` | Page title or first heading or "صفحة N" |
| `canonical_question` | Same as title (future LLM step can improve) |
| `content_type` | `SECTION` |
| `url` | Reader URL `https://shamela.ws/book/<id>/<page>` |
| `book_id` | Shamela book ID |
| `page_number` | Page number |
| `chapter` | First heading |
| `section_headings` | All headings on the page |
| `authors` | `[]` (not provided by the API) |
| `tags` | `["shamela", "<book_id>"]` |
| `ingestion_metadata.parser_notes` | `["shamela_ajax"]` |

## Sample record (JSON)

```json
{
  "record_id": "a7b8c9d0-e1f2-3456-abcd-567890123456",
  "source_id": "shamela_146418",
  "source_type": "html_book",
  "source_tier": "A",
  "language": "ar",
  "canonical_question": "باب: حكم من سب النبي صلى الله عليه وسلم",
  "title": "باب: حكم من سب النبي صلى الله عليه وسلم",
  "content": "نص الصفحة بالكامل...",
  "content_type": "SECTION",
  "url": "https://shamela.ws/book/146418/16",
  "book_id": "146418",
  "page_number": 16,
  "chapter": "باب: حكم من سب النبي صلى الله عليه وسلم",
  "section_headings": ["باب: حكم من سب النبي صلى الله عليه وسلم"],
  "authors": [],
  "tags": ["shamela", "146418"],
  "contains_image": false,
  "image_count": 0,
  "image_alt_text": [],
  "review_status": "AUTO",
  "ingestion_metadata": {
    "spider": "shamela_146418",
    "spider_version": "1",
    "fetched_at": "2026-08-12T10:00:00Z",
    "parsed_at": "2026-08-12T10:00:01Z",
    "source_url": "https://shamela.ws/book/146418/16",
    "raw_path": "data/raw/shamela/146418/page_16.json",
    "parser_notes": ["shamela_ajax"]
  }
}
```

## How to run

### One pre-configured book

```bash
# Encyclopedia Q&A
qna-poc crawl shamela_146418 --slow

# Argumentative books
qna-poc crawl shamela_21506 --slow
qna-poc crawl shamela_170 --slow

# Cap pages during testing
SHAMELA_MAX_PAGES=50 qna-poc crawl shamela_146418 --slow
```

### Add any Shamela book by ID

```bash
qna-poc add-shamela 12345

# Or via env
SHAMELA_BOOK_IDS=123,456,789 qna-poc crawl-all --slow
```

### Bulk crawl from the full catalog

```bash
# 1. Download full catalog (~tens of thousands of books)
python scripts/shamela_catalog.py

# 2. Filter to relevant books (default Arabic keywords)
python scripts/shamela_select_books.py

# 3. Crawl selected books slowly, resumable
python scripts/shamela_crawl_selected.py --slow --resume

# 4. Select ALL books (use with caution)
python scripts/shamela_select_books.py --all
python scripts/shamela_crawl_selected.py --slow --resume --limit 10
```

## Rerun / debug

```bash
# Clear cached raw API responses for one book
rm -rf data/raw/shamela/146418

# Clear parsed output for one book
rm data/parsed/shamela_146418.jsonl data/parsed/shamela_146418_*.jsonl

# Re-crawl
qna-poc crawl shamela_146418 --slow
```

## Known issues

- **Large books:** some Shamela books have thousands of pages. Crawling the full
catalog is a long-running batch job; run it overnight or on a server.
- **No author metadata:** the AJAX response does not include author info. We
can enrich this later from the catalog or book metadata page.
- **Headings as questions:** for category-5 books, the current schema stores the
heading as `canonical_question`. A future generator step will convert headings
into real questions and split long answers into chunks.
- **Rate limiting:** be gentle. Default 2 s per AJAX request is already slow;
use `--slow` (3 s) if you see blocks.

## Why more than the three pre-configured books?

The stakeholder asked: "Shamela all books are needed why only 3??"  
The three pre-configured IDs (`146418`, `21506`, `170`) are examples that match
the six categories. The pipeline supports **any Shamela book ID** through:

- `qna-poc add-shamela <id>`
- `SHAMELA_BOOK_IDS` env var
- `scripts/shamela_select_books.py` filtering the full catalog

The recommended workflow is to run the catalog script, review/extend the keyword
filter, and then bulk-crawl the selection.
