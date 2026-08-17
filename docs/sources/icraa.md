# Source: `icraa`

## Overview

- **Category:** 2 — Real Q&A on websites
- **Language:** English (`en`)
- **Tier:** A — Coverage / objection map
- **URL:** https://icraa.org/our-articles/
- **Source type:** `website_qa`
- **Spider file:** `src/islamic_qna_poc/spiders/icraa.py`
- **Headed helper:** `scripts/crawl_icraa_headed.py`

ICRAA (Islamic Circle for Religious Affairs and Assistance) publishes articles
where the title is often a claim or question being answered. The stakeholder can
access the site manually but the scraper is blocked with 403.

## Technology / blocking

- WordPress Astra theme + Elementor page builder.
- **Direct `httpx` is blocked (403).** Playwright is required.
- Hosted on SiteGround; CAPTCHA/robot challenge possible (`sgcaptcha`).
- Rate limit: default 8 s, slow mode 15 s.
- The user explicitly asked to avoid headless mode for ICRAA, so a headed helper
  script is provided.

## Discovery

1. Fetch `https://icraa.org/our-articles/` with Playwright.
2. Collect all internal links that:
   - Belong to `icraa.org` or `www.icraa.org`.
   - Have exactly one path segment (article slug).
   - Are not utility pages (`our-articles`, `list-of-articles`, `downloads`,
     `blogs`, `about-us`, `contact-us`, `donate`) or `wp-*` paths.

## Parsing

For each article URL:

1. Extract the title from `h1.entry-title`, falling back to
   `meta[property="og:title"]`.
2. Extract the author from `meta[name="author"]`.
3. Extract the body from `div.elementor-widget-theme-post-content`, falling
   back to `<main>` or `<article>`.
4. Count images, collect `alt` text.
5. Collect category tags (`a[rel="category tag"]`).

## Output fields

| Field | Value / source |
|---|---|
| `record_id` | UUIDv5 from `icraa:<url>` |
| `source_id` | `icraa` |
| `source_type` | `website_qa` |
| `source_tier` | `A` |
| `language` | `en` |
| `title` | Article title |
| `canonical_question` | Same as title (future generator may improve) |
| `content_type` | `ARTICLE` |
| `url` | Full article URL |
| `authors` | `["author name"]` if found, else `[]` |
| `tags` | Categories from the page |
| `contains_image` / `image_count` / `image_alt_text` | Detected from body images |
| `ingestion_metadata.spider` | `icraa` |

## Sample record (JSON)

```json
{
  "record_id": "d4e5f6a7-b8c9-0123-defa-234567890123",
  "source_id": "icraa",
  "source_type": "website_qa",
  "source_tier": "A",
  "language": "en",
  "canonical_question": "Is the Trinity a coherent doctrine?",
  "title": "Is the Trinity a coherent doctrine?",
  "content": "Full article text...",
  "content_type": "ARTICLE",
  "url": "https://icraa.org/is-the-trinity-coherent/",
  "authors": [],
  "tags": ["Christianity", "Theology"],
  "contains_image": false,
  "image_count": 0,
  "image_alt_text": [],
  "review_status": "AUTO",
  "ingestion_metadata": {
    "spider": "icraa",
    "spider_version": "1",
    "fetched_at": "2026-08-12T10:00:00Z",
    "parsed_at": "2026-08-12T10:00:04Z",
    "source_url": "https://icraa.org/is-the-trinity-coherent/",
    "raw_path": "data/raw/icraa/is-the-trinity-coherent_abc123.html",
    "parser_notes": []
  }
}
```

## How to run

```bash
# Headless (may be blocked)
qna-poc crawl icraa --slow --resume --limit 10

# Headed (recommended): opens a browser window
qna-poc crawl icraa --slow --headed --resume --limit 10

# Standalone headed helper with manual CAPTCHA wait
python scripts/crawl_icraa_headed.py --limit 10
```

## Cookie setup

Because ICRAA is especially sensitive, exporting cookies from the stakeholder's
browser is the most reliable path:

1. Open `https://icraa.org/our-articles/` in a normal browser.
2. Solve any CAPTCHA if shown.
3. Export cookies as JSON.
4. Import:
   ```bash
   qna-poc import-cookies ~/Downloads/icraa_cookies.json --source icraa
   ```
5. Run:
   ```bash
   COOKIES_JSON_PATH=data/cookies/icraa_cookies.json \
     qna-poc crawl icraa --slow --resume --limit 10
   ```

## Rerun / debug

```bash
# Clear cached CAPTCHA/error pages
qna-poc clear-cache icraa

# Re-run with force (re-fetch)
qna-poc crawl icraa --slow --force --resume --limit 10
```

## Known issues

- SiteGround blocks headless Playwright frequently. Use headed mode or cookies.
- The standalone `scripts/crawl_icraa_headed.py` waits up to 5 minutes for you to
  solve a CAPTCHA before continuing.
