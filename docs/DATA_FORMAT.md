# Data Format

This document describes every record produced by the ingestion pipeline. All
records are Pydantic models defined in `src/islamic_qna_poc/models.py` and are
serialized as one JSON object per line (JSONL).

## File layout

```
data/
├── raw/                  # bytes downloaded from sources (HTML, PDF, API JSON)
│   └── <source_id>/...
├── parsed/               # one JSONL per source
│   ├── <source_id>.jsonl
│   ├── <source_id>_errors.jsonl
│   └── <source_id>_discovered.jsonl
├── normalized/           # unified, deduplicated output
│   ├── normalized.jsonl
│   ├── normalized_by_source.json
│   └── normalization_report.json
├── generated/            # LLM-derived QAs, Shamela catalog/selections
└── embeddings/           # vectors + payloads for Qdrant (future)
```

## Interchange format: JSONL

- One valid JSON object per line.
- UTF-8 encoding.
- `ensure_ascii=False` so Arabic text is human-readable.
- Every line must validate against `SourceRecord`.

## Core model: `SourceRecord`

| Field | Type | Required | Description |
|---|---|---|---|
| `record_id` | `str` | ✅ | Deterministic UUIDv5: `uuid5(NAMESPACE_DNS, "<source_id>:<url>:<fragment>")` |
| `source_id` | `str` | ✅ | Internal source identifier, e.g. `basaer`, `shamela_146418` |
| `source_type` | `Literal` | ✅ | One of: `website_article`, `website_qa`, `html_book`, `pdf_book`, `pdf_rag_chunk` |
| `source_tier` | `SourceTier` | ✅ | `A`, `B`, or `C` |
| `language` | `Literal["ar","en","mixed"]` | ✅ | Detected or declared language |
| `canonical_question` | `str \| None` | ✅ | The question this record answers (may equal title for now) |
| `title` | `str` | ✅ | Original title / heading |
| `content` | `str` | ✅ | Main text content |
| `content_type` | `ContentType` | ✅ | `question`, `answer`, `article`, `section`, `chunk` |
| `url` | `HttpUrl \| str \| None` | ✅ | Public URL or reader URL |
| `book_id` | `str \| None` | ✅ | For book sources (Shamela book ID, PDF filename, etc.) |
| `page_number` | `int \| None` | ✅ | Page or question number |
| `chapter` | `str \| None` | ✅ | Chapter / section name |
| `section_headings` | `list[str]` | ✅ | Headings hierarchy on the page |
| `authors` | `list[str]` | ✅ | Authors when known |
| `tags` | `list[str]` | ✅ | Categories, keywords, source tags |
| `audience` | `Audience \| None` | ✅ | `internal_muslim`, `external_skeptic`, `mixed` |
| `objection_type` | `list[ObjectionType] \| None` | ✅ | `logical`, `historical`, `moral`, `scientific`, `textual`, `emotional` |
| `citations` | `list[Citation]` | ✅ | Extracted citations (Qur'an, hadith, references) |
| `contains_image` | `bool` | ✅ | True if the original page had images |
| `image_count` | `int` | ✅ | Number of images detected |
| `image_alt_text` | `list[str]` | ✅ | Alt text from images (used when image-only answers are excluded) |
| `review_status` | `ReviewStatus` | ✅ | `auto`, `reviewed`, `excluded` |
| `ingestion_metadata` | `IngestionMetadata` | ✅ | Provenance: spider, timestamps, raw path, parser notes |

## Enums

```python
class SourceTier(StrEnum):
    A = "A"  # coverage / objection map
    B = "B"  # argumentative depth
    C = "C"  # authoritative grounding

class ContentType(StrEnum):
    QUESTION = "question"
    ANSWER = "answer"
    ARTICLE = "article"
    SECTION = "section"
    CHUNK = "chunk"

class ReviewStatus(StrEnum):
    AUTO = "auto"
    REVIEWED = "reviewed"
    EXCLUDED = "excluded"

class Audience(StrEnum):
    INTERNAL_MUSLIM = "internal_muslim"
    EXTERNAL_SKEPTIC = "external_skeptic"
    MIXED = "mixed"

class ObjectionType(StrEnum):
    LOGICAL = "logical"
    HISTORICAL = "historical"
    MORAL = "moral"
    SCIENTIFIC = "scientific"
    TEXTUAL = "textual"
    EMOTIONAL = "emotional"
```

## Sub-models

### `Citation`

```json
{
  "text": "إنما الأعمال بالنيات",
  "source": "صحيح البخاري",
  "reference": "1",
  "url": null
}
```

| Field | Description |
|---|---|
| `text` | The cited text |
| `source` | Book or source name |
| `reference` | Page, hadith number, verse, etc. |
| `url` | Optional public link |

### `IngestionMetadata`

```json
{
  "spider": "basaer",
  "spider_version": "1",
  "fetched_at": "2026-08-12T10:00:00Z",
  "parsed_at": "2026-08-12T10:00:01Z",
  "source_url": "https://basaer.shuounislamiya.org/pages/part1/q42.html",
  "raw_path": "data/raw/basaer/q42_abc123.html",
  "parser_notes": ["question_number=42"]
}
```

## Field meanings by source type

### `website_article`

- `canonical_question` = article title (the title is treated as the central
  question/claim).
- `content_type` = `ARTICLE`.
- `url` = article URL.
- `page_number` usually `null`.

### `website_qa`

- `canonical_question` = question title.
- `content_type` = `ANSWER` (if one record per Q&A) or `ARTICLE` (if the page is
  an article-style answer).
- `url` = question / article URL.
- `page_number` = question number if available.

### `html_book`

- `canonical_question` = page heading / title (future generator turns headings
  into questions).
- `content_type` = `SECTION`.
- `url` = reader URL.
- `book_id` = book identifier.
- `page_number` = reader page number.
- `chapter` / `section_headings` = extracted headings.

### `pdf_book` (future)

- `canonical_question` = generated from heading.
- `content_type` = `SECTION` or `ANSWER`.
- `url` = local file path or original download URL.
- `book_id` = PDF identifier.
- `page_number` = PDF page number.

### `pdf_rag_chunk` (future)

- `canonical_question` = generated question for the chunk.
- `content_type` = `CHUNK`.
- `url` = local file path.
- `book_id` = PDF identifier.
- `page_number` = PDF page range.

## Deduplication

The normalizer (`qna-poc normalize`) deduplicates by:

```python
key = (source_id, str(url), sha256(content).hexdigest())
```

Records with the same source, URL, and content hash are dropped. The
normalization report (`data/normalized/normalization_report.json`) records how
many duplicates were removed.

## Validation

Every parsed line can be validated with:

```bash
python -c "
from islamic_qna_poc.models import SourceRecord
import json
with open('data/parsed/basaer.jsonl') as f:
    for line in f:
        SourceRecord.model_validate_json(line)
print('All valid')
"
```

## Sample minimal record

```json
{
  "record_id": "11111111-2222-3333-4444-555555555555",
  "source_id": "example",
  "source_type": "website_qa",
  "source_tier": "B",
  "language": "ar",
  "canonical_question": "Example question?",
  "title": "Example question?",
  "content": "Example answer content.",
  "content_type": "ANSWER",
  "url": "https://example.com/q1",
  "book_id": null,
  "page_number": 1,
  "chapter": null,
  "section_headings": [],
  "authors": [],
  "tags": ["example"],
  "audience": "mixed",
  "objection_type": ["logical"],
  "citations": [],
  "contains_image": false,
  "image_count": 0,
  "image_alt_text": [],
  "review_status": "auto",
  "ingestion_metadata": {
    "spider": "example",
    "spider_version": "1",
    "fetched_at": "2026-08-12T10:00:00Z",
    "parsed_at": "2026-08-12T10:00:01Z",
    "source_url": "https://example.com/q1",
    "raw_path": "data/raw/example/q1_abc123.html",
    "parser_notes": []
  }
}
```
