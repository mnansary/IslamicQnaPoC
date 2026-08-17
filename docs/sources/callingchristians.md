# Source: `callingchristians`

## Overview

- **Category:** 2 — Real Q&A on websites
- **Language:** English (`en`)
- **Tier:** B — Argumentative depth
- **URL:** https://callingchristians.com/faqs/
- **Source type:** `website_qa`
- **Spider file:** `src/islamic_qna_poc/spiders/callingchristians.py`

Calling Christians is a WordPress FAQ archive where each post answers one
question. The stakeholder noted that answers which rely on images should be
skipped; the spider flags image-only answers as `review_status=EXCLUDED`.

## Technology / blocking

- WordPress blog with date-based permalinks (`/YYYY/MM/DD/slug/`).
- Direct `httpx` requests succeed.
- No cookies required.
- Rate limit: default 3 s, slow mode 6 s.

## Discovery

1. Start at `/faqs/`.
2. Collect post links matching `/\d{4}/\d{2}/\d{2}/slug/`.
3. Follow `a.next` pagination links until no more pages or page 50.

## Parsing

For each post:

1. Extract the title from `h1.entry-title`.
2. Extract the author from `span.author.vcard`.
3. Extract the body from `div.entry.clearfix`, falling back to `<article>` or
   `div.entry-content`.
4. Remove sharing/rating blocks (`sharedaddy`, `cs-rating`, `jp-post-flair`,
   `postinfo`, `comments-area`).
5. Count images, collect `alt` text.
6. If `image_count > 0` and text tokens < 30, set `review_status=EXCLUDED`.

## Output fields

| Field | Value / source |
|---|---|
| `record_id` | UUIDv5 from `callingchristians:<url>` |
| `source_id` | `callingchristians` |
| `source_type` | `website_qa` |
| `source_tier` | `B` |
| `language` | `en` |
| `title` | Post title |
| `canonical_question` | Same as title |
| `content_type` | `ANSWER` |
| `url` | Full post URL |
| `authors` | `["author name"]` if found, else `[]` |
| `tags` | `["faq"]` |
| `contains_image` / `image_count` / `image_alt_text` | Detected from body images |
| `review_status` | `EXCLUDED` if image-only, otherwise `AUTO` |
| `ingestion_metadata.parser_notes` | `["text_tokens=N"]` |

## Sample record (JSON)

```json
{
  "record_id": "e5f6a7b8-c9d0-1234-efab-345678901234",
  "source_id": "callingchristians",
  "source_type": "website_qa",
  "source_tier": "B",
  "language": "en",
  "canonical_question": "Did Muhammad copy from Jewish sources?",
  "title": "Did Muhammad copy from Jewish sources?",
  "content": "Full answer text...",
  "content_type": "ANSWER",
  "url": "https://callingchristians.com/2020/01/15/did-muhammad-copy/",
  "authors": ["Stew"],
  "tags": ["faq"],
  "contains_image": false,
  "image_count": 0,
  "image_alt_text": [],
  "review_status": "AUTO",
  "ingestion_metadata": {
    "spider": "callingchristians",
    "spider_version": "1",
    "fetched_at": "2026-08-12T10:00:00Z",
    "parsed_at": "2026-08-12T10:00:01Z",
    "source_url": "https://callingchristians.com/2020/01/15/did-muhammad-copy/",
    "raw_path": "data/raw/callingchristians/did-muhammad-copy_abc123.html",
    "parser_notes": ["text_tokens=412"]
  }
}
```

## How to run

```bash
qna-poc crawl callingchristians --limit 10
qna-poc crawl callingchristians
```

## Rerun / debug

```bash
qna-poc clear-cache callingchristians
qna-poc crawl callingchristians --resume
```

## Known issues

- Image-only answers are flagged as excluded. A future reviewer can override
  this if the image alt text is sufficient.
