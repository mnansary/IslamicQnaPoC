# Source: `sapience`

## Overview

- **Category:** 1 — Articles about specific subjects / rebuttals
- **Language:** English (`en`)
- **Tier:** B — Argumentative depth
- **URL:** https://www.sapienceinstitute.org/essays-and-articles/
- **Source type:** `website_article`
- **Spider file:** `src/islamic_qna_poc/spiders/sapience.py`

Sapience Institute publishes long-form English essays and articles. The archive
paginates like a standard WordPress site, but direct `httpx` requests receive
HTTP 403, so Playwright is required.

## Technology / blocking

- WordPress with BeTheme.
- **Direct `httpx` is blocked (403).** Playwright must be used.
- Hosted on SiteGround, which can serve a CAPTCHA/robot challenge (`sgcaptcha`).
- Rate limit: default 8 s, slow mode 15 s.
- Cookies help: the stakeholder can access the site manually and export cookies.

## Discovery

The spider paginates `/essays-and-articles/page/N/` up to page 30. On each page
it collects article links that:

- Belong to `sapienceinstitute.org` or `www.sapienceinstitute.org`.
- Have exactly one path segment (direct slug).
- Exclude utility slugs such as `essays-and-articles`, `about`, `our-services`,
  `request`, `contact`, `volunteer`, `read`, `books`, `sapient-answers`, etc.

## Parsing

For each article URL:

1. Extract the title from `h1.entry-title` or `h1.title`, falling back to
   `meta[property="og:title"]` or `<title>`.
2. Extract the author from `meta[name="author"]`.
3. Extract the body from the first available of:
   - `div.post-content`
   - `div.entry-content`
   - `<main>`
   - `<article>`
4. Count images, collect `alt` text.
5. Clean whitespace with `clean_text()`.

## Output fields

| Field | Value / source |
|---|---|
| `record_id` | UUIDv5 from `sapience:<url>` |
| `source_id` | `sapience` |
| `source_type` | `website_article` |
| `source_tier` | `B` |
| `language` | `en` |
| `title` | Article title |
| `canonical_question` | Same as title |
| `content_type` | `ARTICLE` |
| `url` | Full article URL |
| `authors` | `["author name"]` if found, else `[]` |
| `tags` | `["essay"]` |
| `contains_image` / `image_count` / `image_alt_text` | Detected from body images |
| `ingestion_metadata.spider` | `sapience` |
| `ingestion_metadata.parser_notes` | `["playwright"]` |

## Sample record (JSON)

```json
{
  "record_id": "b2c3d4e5-f6a7-8901-bcde-f12345678901",
  "source_id": "sapience",
  "source_type": "website_article",
  "source_tier": "B",
  "language": "en",
  "canonical_question": "Does the Qur'an endorse violence?",
  "title": "Does the Qur'an endorse violence?",
  "content": "Full article text...",
  "content_type": "ARTICLE",
  "url": "https://www.sapienceinstitute.org/does-the-quran-endorse-violence/",
  "authors": ["Dr. X"],
  "tags": ["essay"],
  "contains_image": false,
  "image_count": 0,
  "image_alt_text": [],
  "review_status": "AUTO",
  "ingestion_metadata": {
    "spider": "sapience",
    "spider_version": "1",
    "fetched_at": "2026-08-12T10:00:00Z",
    "parsed_at": "2026-08-12T10:00:05Z",
    "source_url": "https://www.sapienceinstitute.org/does-the-quran-endorse-violence/",
    "raw_path": "data/raw/sapience/does-the-quran-endorse-violence_abc123.html",
    "parser_notes": ["playwright"]
  }
}
```

## How to run

```bash
# Always use --slow for Sapience
qna-poc crawl sapience --slow --resume --limit 5

# If CAPTCHA appears, use cookies
COOKIES_JSON_PATH=data/cookies/sapience_cookies.json qna-poc crawl sapience --slow --resume --limit 5
```

## Cookie setup

The stakeholder has manual access to Sapience. To let the scraper reuse that
session:

1. Install a cookie-export browser extension (e.g. "Cookie-Editor").
2. Export cookies for `sapienceinstitute.org` as JSON.
3. Import into the project:
   ```bash
   qna-poc import-cookies ~/Downloads/sapience_cookies.json --source sapience
   ```
4. Run with `COOKIES_JSON_PATH=data/cookies/sapience_cookies.json`.

See `docs/cookie_export_guide.md` for detailed screenshots and alternatives.

## Rerun / debug

```bash
# Clear cached CAPTCHA/error pages
qna-poc clear-cache sapience

# Try again slowly
qna-poc crawl sapience --slow --force --resume --limit 5

# Inspect errors
jq . data/parsed/sapience_errors.jsonl | head -20
```

## Known issues

- SiteGround CAPTCHA can block Playwright. Mitigations: `--slow`, cookies,
  headed browser, or manual XML export from the site owner.
- Because Playwright launches a full browser, this is the slowest source. Run it
  overnight or with `--limit` during testing.
