# Source: `basaer`

## Overview

- **Category:** 2 — Real Q&A on websites
- **Language:** Arabic (`ar`)
- **Tier:** A — Coverage / objection map
- **URL:** https://basaer.shuounislamiya.org/index.html
- **Source type:** `website_qa`
- **Spider file:** `src/islamic_qna_poc/spiders/basaer.py`

Basaer is a static HTML book of questions and answers. It has 3 parts, each
with its own index, and every question lives on a page like
`pages/part1/q42.html`. The book is authored by Dr. Haytham Talaat
(د. هيثم طلعت).

## Technology / blocking

- Pure static HTML (no JavaScript, no CMS).
- Direct `httpx` requests succeed.
- No cookies required.
- Rate limit: default 2 s, slow mode 4 s.

## Discovery

1. Fetch `index.html`.
2. Collect all links matching `pages/part\d+/(?:ch\d+/)?q\d+\.html`.
3. Fetch each part index (`pages/part1/index.html`, `part2`, `part3`) and
   collect the same links.
4. Deduplicate and sort.

## Parsing

For each question page:

1. `div.article-number` gives the question number.
2. `h1.article-title` gives the title / canonical question.
3. `div.article-breadcrumb` gives chapter/section headings.
4. `div.article-content` gives the answer.
5. `div.footnotes-section` gives references; appended to content under
   "المراجع:".

## Output fields

| Field | Value / source |
|---|---|
| `record_id` | UUIDv5 from `basaer:<url>` |
| `source_id` | `basaer` |
| `source_type` | `website_qa` |
| `source_tier` | `A` |
| `language` | `ar` |
| `title` | Question title |
| `canonical_question` | Same as title |
| `content_type` | `ANSWER` (the whole page is one Q&A) |
| `url` | Full question URL |
| `page_number` | Question number from `div.article-number` |
| `chapter` | Last breadcrumb segment |
| `section_headings` | Breadcrumb segments (minus root) |
| `authors` | `["د. هيثم طلعت"]` |
| `tags` | `["بصائر", "<chapter>"]` |
| `contains_image` / `image_count` / `image_alt_text` | Detected from content images |
| `ingestion_metadata.spider` | `basaer` |
| `ingestion_metadata.parser_notes` | `["question_number=N"]` |

## Sample record (JSON)

```json
{
  "record_id": "c3d4e5f6-a7b8-9012-cdef-123456789012",
  "source_id": "basaer",
  "source_type": "website_qa",
  "source_tier": "A",
  "language": "ar",
  "canonical_question": "ما حكم صيام يوم عرفة؟",
  "title": "ما حكم صيام يوم عرفة؟",
  "content": "يجوز صيام يوم عرفة...\n\nالمراجع:\nرواه مسلم",
  "content_type": "ANSWER",
  "url": "https://basaer.shuounislamiya.org/pages/part1/q42.html",
  "page_number": 42,
  "chapter": "الصيام",
  "section_headings": ["العبادات", "الصيام"],
  "authors": ["د. هيثم طلعت"],
  "tags": ["بصائر", "الصيام"],
  "contains_image": true,
  "image_count": 1,
  "image_alt_text": ["رسم توضيحي لأيام التشريق"],
  "review_status": "AUTO",
  "ingestion_metadata": {
    "spider": "basaer",
    "spider_version": "1",
    "fetched_at": "2026-08-12T10:00:00Z",
    "parsed_at": "2026-08-12T10:00:01Z",
    "source_url": "https://basaer.shuounislamiya.org/pages/part1/q42.html",
    "raw_path": "data/raw/basaer/q42_abc123.html",
    "parser_notes": ["question_number=42"]
  }
}
```

## How to run

```bash
# Quick test
qna-poc crawl basaer --limit 10

# Full book (122 questions)
qna-poc crawl basaer
```

## Rerun / debug

```bash
qna-poc clear-cache basaer
qna-poc crawl basaer
```

## Known issues

- None. This is the most reliable source in the pipeline.
