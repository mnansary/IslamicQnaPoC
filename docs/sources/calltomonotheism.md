# Source: `calltomonotheism`

## Overview

- **Category:** 2 — Real Q&A on websites
- **Language:** English (`en`)
- **Tier:** B — Argumentative depth
- **URL:** https://www.call-to-monotheism.com/refutations_
- **Source type:** `website_qa`
- **Spider file:** `src/islamic_qna_poc/spiders/calltomonotheism.py`

Call-to-Monotheism is an older static HTML site with category pages under
`/refuting_*` and article pages. The spider recursively walks the category tree
and collects article slugs.

## Technology / blocking

- Static HTML, no CMS, no JavaScript.
- Direct `httpx` requests succeed.
- No cookies required.
- Rate limit: default 3 s, slow mode 6 s.

## Discovery

1. Start at `/refutations_`.
2. Recursively visit pages whose first path segment starts with `refuting_`.
3. Collect article links whose first path segment is not a category or utility
   page (`home`, `what_s_new_`, `christianity`, `refutations_`, `contact_me`,
   `search`, `inc`).
4. Normalize `http` and `https` to `https://www.call-to-monotheism.com`.

## Parsing

For each article:

1. Extract the title from `<title>`, falling back to the first large `<font>`
   heading (`size="4|5|6"`).
2. Extract the body from `div.esbModtx`, falling back to the main content cell
   (`td[valign="top"][width="99%"]`).
3. Count images, collect `alt` text.

## Output fields

| Field | Value / source |
|---|---|
| `record_id` | UUIDv5 from `calltomonotheism:<url>` |
| `source_id` | `calltomonotheism` |
| `source_type` | `website_qa` |
| `source_tier` | `B` |
| `language` | `en` |
| `title` | Article title |
| `canonical_question` | Same as title |
| `content_type` | `ARTICLE` |
| `url` | Normalized article URL (`https://www.call-to-monotheism.com/...`) |
| `authors` | `[]` (not exposed on the page) |
| `tags` | `["refutation"]` |
| `contains_image` / `image_count` / `image_alt_text` | Detected from body images |
| `ingestion_metadata.spider` | `calltomonotheism` |

## Sample record (JSON)

```json
{
  "record_id": "f6a7b8c9-d0e1-2345-fabc-456789012345",
  "source_id": "calltomonotheism",
  "source_type": "website_qa",
  "source_tier": "B",
  "language": "en",
  "canonical_question": "Refuting the false claim that the Qur'an denies the crucifixion",
  "title": "Refuting the false claim that the Qur'an denies the crucifixion",
  "content": "Full refutation text...",
  "content_type": "ARTICLE",
  "url": "https://www.call-to-monotheism.com/refuting_crucifixion_claim.htm",
  "authors": [],
  "tags": ["refutation"],
  "contains_image": false,
  "image_count": 0,
  "image_alt_text": [],
  "review_status": "AUTO",
  "ingestion_metadata": {
    "spider": "calltomonotheism",
    "spider_version": "1",
    "fetched_at": "2026-08-12T10:00:00Z",
    "parsed_at": "2026-08-12T10:00:01Z",
    "source_url": "https://www.call-to-monotheism.com/refuting_crucifixion_claim.htm",
    "raw_path": "data/raw/calltomonotheism/refuting_crucifixion_claim_abc123.html",
    "parser_notes": []
  }
}
```

## How to run

```bash
qna-poc crawl calltomonotheism --limit 10
qna-poc crawl calltomonotheism
```

## Rerun / debug

```bash
qna-poc clear-cache calltomonotheism
qna-poc crawl calltomonotheism --resume
```

## Known issues

- The site uses old HTML (`<font>` tags, table layouts). If the theme is
  redesigned, the parser will need new selectors.
- Some links use `http`; the spider normalizes them to `https`.
