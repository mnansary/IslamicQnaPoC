# Source: `almohaweron`

## Overview

- **Category:** 1 — Articles about specific subjects / rebuttals
- **Language:** Arabic (`ar`)
- **Tier:** B — Argumentative depth
- **URL:** https://almohaweron.co/criticism/
- **Source type:** `website_article`
- **Spider file:** `src/islamic_qna_poc/spiders/almohaweron.py`

Al-Mohaweron is a WordPress site publishing Arabic apologetic articles under
`/criticism/`. Article titles are usually the central question or claim being
addressed, so the title is used as the `canonical_question`.

## Technology / blocking

- WordPress archive with pagination at `/criticism/page/N/`.
- Direct `httpx` requests succeed (no JavaScript, no CAPTCHA observed).
- No cookies required.
- Rate limit: default 3 s, slow mode 6 s.

## Discovery

The spider paginates `/criticism/page/N/` until two consecutive empty pages or
page 50 is reached. On each page it collects links that:

- Belong to `almohaweron.co` or `www.almohaweron.co`.
- Have exactly one path segment (i.e. are direct article slugs).
- Are not utility pages such as `criticism`, `about`, `contact`, `category`,
  `tag`, `author`, `page`, `feed`, or `wp-content`.

## Parsing

For each article URL:

1. Extract the title from `h1.post-title`, falling back to `meta[property="og:title"]`.
2. Extract the author from `meta[name="author"]`.
3. Extract the body from `div.entry-content`.
4. Count images, collect `alt` text.
5. Clean whitespace with `clean_text()`.

## Output fields

| Field | Value / source |
|---|---|
| `record_id` | UUIDv5 from `almohaweron:<url>` |
| `source_id` | `almohaweron` |
| `source_type` | `website_article` |
| `source_tier` | `B` |
| `language` | `ar` |
| `title` | Article title |
| `canonical_question` | Same as title |
| `content_type` | `ARTICLE` |
| `url` | Full article URL |
| `authors` | `["author name"]` if found, else `[]` |
| `tags` | `["criticism"]` |
| `contains_image` / `image_count` / `image_alt_text` | Detected from body images |
| `ingestion_metadata.spider` | `almohaweron` |
| `ingestion_metadata.source_url` | Article URL |
| `ingestion_metadata.raw_path` | Path under `data/raw/almohaweron/` |

## Sample record (JSON)

```json
{
  "record_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "source_id": "almohaweron",
  "source_type": "website_article",
  "source_tier": "B",
  "language": "ar",
  "canonical_question": "هل القرآن يأمر بقتل المرتد؟",
  "title": "هل القرآن يأمر بقتل المرتد؟",
  "content": "نص المقال بالكامل...",
  "content_type": "ARTICLE",
  "url": "https://almohaweron.co/post-slug/",
  "authors": ["فلان الفلاني"],
  "tags": ["criticism"],
  "contains_image": false,
  "image_count": 0,
  "image_alt_text": [],
  "review_status": "AUTO",
  "ingestion_metadata": {
    "spider": "almohaweron",
    "spider_version": "1",
    "fetched_at": "2026-08-12T10:00:00Z",
    "parsed_at": "2026-08-12T10:00:01Z",
    "source_url": "https://almohaweron.co/post-slug/",
    "raw_path": "data/raw/almohaweron/post-slug_abc123.html",
    "parser_notes": []
  }
}
```

## How to run

```bash
# Quick test
qna-poc crawl almohaweron --limit 10

# Full archive
qna-poc crawl almohaweron

# Resume after interruption
qna-poc crawl almohaweron --resume
```

## Rerun / debug

```bash
# Clear raw cache for this source
qna-poc clear-cache almohaweron

# Inspect parsed output
head -1 data/parsed/almohaweron.jsonl | python -m json.tool
```

## Known issues

- None currently. The site is static and well-structured.
- If the WordPress theme changes, update selectors in
  `src/islamic_qna_poc/spiders/almohaweron.py`.
