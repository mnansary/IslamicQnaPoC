# Step 16 — Answer chunker & argumentative unit splitter

> **Master plan reference:** Section 4, Step 16
> **Status:** AUTO
> **Estimated effort:** 2 days
> **Owner:** ingestion engineer
> **Last updated:** 2026-08-12


## 1. Purpose & one-sentence goal

Split long answers, articles, and book sections into retrieval-sized chunks based on headings and semantic paragraph boundaries, while preserving citations and metadata.

This step is a self-contained deliverable. When it is finished, the repository
should contain the artifacts listed in Section 8, the acceptance criteria in
Section 11 should be met, and the next step in the manifest should be unblocked.


## 2. Scope

### 2.1 In scope

- Read `data/parsed/` and `data/generated/` JSONLs.
- For each record with `content` longer than configured token/character limit:
  - First split by headings (h1/h2/h3) if present.
  - If a chunk is still too long, split by semantic paragraph boundaries with
    overlap.
- Preserve all metadata, citations, and provenance in every chunk.
- Update `record_id` deterministically using a chunk suffix.
- Write chunked records to `data/generated/chunks.jsonl`.


### 2.2 Out of scope (defer to later steps)

- No LLM summarization of chunks.
- No embedding computation here (Step 18).
- No dedup here (Step 17).


### 2.3 Boundaries & interfaces
- Inputs come only from the paths documented in Section 7.
- Outputs are written only to the paths documented in Section 7.
- No spider or generator may call an LLM unless this step explicitly allows it.
- All code follows the conventions locked in `AGENTS.md` (Step 02).
- All secrets are read from environment variables or `.env`, never hard-coded.


## 3. Prerequisites

### 3.1 Upstream steps that must be complete

- Step 01, 02, 04 complete.
- Step 04 normalizer has whitespace helpers.
- Parsed or generated records exist.


### 3.2 Technical prerequisites
- Python 3.11+ installed and on `PATH`.
- `uv`, `pip`, or `poetry` available for dependency installation.
- Git repository initialized in `/home/ansary/ISLAMIC/qna/qna-rag-spider`.
- `data/raw`, `data/parsed`, `data/normalized`, `data/generated`,
  `data/embeddings` directories exist (created in Step 01).
- `loguru`, `pydantic`, `typer`, `httpx`, `pytest`, `ruff` installed.
- If Playwright is needed, `playwright install` has been run.
- If PDF/OCR is needed, `pymupdf`, `pdfplumber`, `pytesseract`, and the
  `ara` Tesseract language pack are installed.
- A stable internet connection for test fetches (or cached fixtures available).

### 3.3 Knowledge prerequisites
- Familiarity with the source website or book structure (see Section 5).
- Understanding of the unified `SourceRecord` schema (Step 04).
- Agreement on source tier mapping from `AGENTS.md`.


## 4. Source details


| Field | Value |
|-------|-------|
| Source | Long answers/articles/sections from all prior steps |
| Tier | Inherits original tier |
| Type | `chunk` |
| Language | Inherits original language |
| Expected volume | 1–10 chunks per long record |
| Structure | Argumentative units |



## 5. Design decisions

The following decisions are locked for this step. If you want to change one,
update this plan and notify the team before coding.


- Heading split is preferred because it respects argument structure.
- Paragraph split uses sentence boundaries and paragraph breaks, not naive
  character slicing.
- Overlap is measured in characters or sentences, not tokens (token counting
  optional).
- Each chunk copies `citations`, `section_headings`, `url`, `book_id`,
  `page_number`, etc.
- `content_type` becomes `chunk`.
- `canonical_question` is copied from parent so every chunk is retrievable by
  the same question.


### 5.8 General defensive-design rules
- **Fail soft, not hard:** a missing author, date, or tag must produce `null`
  in the record, never a crash.
- **Deterministic IDs:** every record uses `uuid.uuid5(NAMESPACE_DNS,
  f"{source_id}:{canonical_url}:{fragment}")` so reruns do not create
  duplicates.
- **Immutable raw cache:** downloaded bytes are stored once and never modified.
  Re-parsing uses the cached copy.
- **Respectful rate limiting:** default 1 request/second, max 3 req/s, with
  exponential backoff on `429`/`503`.
- **No LLM at extraction:** extraction is deterministic HTML/PDF parsing. LLM
  appears only in later generation steps (15–16).
- **Observability:** every spider logs start URL, discovered count, parsed
  count, error count, and a sample of URLs.


## 6. Data flow


1. Read input JSONLs.
2. Filter records longer than threshold.
3. Apply heading-based split.
4. Apply paragraph-based split with overlap.
5. Build child records with chunk suffix in ID.
6. Validate and write.


### 6.7 Data lineage guarantees
- Every output record contains `ingestion_metadata` with `fetched_at`,
  `parsed_at`, `parser_version`, and `source_url`.
- Every output JSONL line is valid JSON and validates against the Pydantic
  schema before being written.
- Validation failures are written to a parallel `<source>_errors.jsonl` file
  with the raw payload and the validation error message.
- No record is silently dropped; it is either written to the success stream
  or to the error stream with a reason.


## 7. File paths & module map

### 7.1 Repository layout relevant to this step
```
/home/ansary/ISLAMIC/qna/qna-rag-spider/

├── src/islamic_qna_poc/
│   └── generators/
│       └── answer_chunker.py
├── tests/
│   ├── fixtures/
│   │   └── long_answer.json
│   └── generators/
│       └── test_answer_chunker.py
└── data/
    └── generated/
        ├── chunks.jsonl
        └── chunks_errors.jsonl

```

### 7.2 Module responsibilities
- `src/islamic_qna_poc/config.py` — source registry, rate limits, tier mapping.
- `src/islamic_qna_poc/models.py` — Pydantic schemas shared by all spiders.
- `src/islamic_qna_poc/core/fetcher.py` — HTTP/Playwright fetch with cache.
- `src/islamic_qna_poc/core/cache.py` — disk cache keyed by URL+headers.
- `src/islamic_qna_poc/core/parser.py` — abstract `BaseSpider` interface.
- `src/islamic_qna_poc/core/normalizer.py` — schema normalization helpers.
- `src/islamic_qna_poc/cli.py` — Typer CLI entry points.

### 7.3 Output conventions
- Parsed output: `data/parsed/<source_id>.jsonl`
- Error output: `data/parsed/<source_id>_errors.jsonl`
- Logs: `data/logs/<source_id>_<timestamp>.log`
- Cache: `data/raw/<source_id>/<hashed_url>/`


## 8. Data schema

Every record produced by this step must conform to the unified schema defined
in Step 04. The fields most relevant to this step are highlighted below.


### 8.1 Record expectations
- `record_id` = `<parent_id>:chunk-<n>`.
- `content_type` = `chunk`.
- `section_headings` includes parent headings plus any sub-heading.
- `page_number` copied from parent.


### 8.2 Core schema fields
- `record_id` — deterministic UUID5 from source + URL + fragment.
- `source_id` — short kebab-case identifier, e.g. `almohaweron`.
- `source_type` — one of `website_article`, `website_qa`, `html_book`,
  `pdf_book`, `pdf_rag_chunk`.
- `source_tier` — `A`, `B`, or `C` from `AGENTS.md`.
- `language` — `ar`, `en`, or `mixed`.
- `canonical_question` — the question this record answers, if known.
- `title` — original title / heading / page title.
- `content` — cleaned full text of the answer/article/section.
- `content_type` — `question`, `answer`, `article`, `section`, or `chunk`.
- `url` — canonical URL of the source page, when applicable.
- `book_id` — Shamela book ID or PDF filename stem.
- `page_number` — page in the original source.
- `chapter` — chapter/section name, if identifiable.
- `section_headings` — ordered list of headings above this record.
- `authors` — list of authors when identifiable.
- `tags` — free-form tags, including source category and language.
- `audience` — `internal_muslim`, `external_skeptic`, or `mixed`.
- `objection_type` — list of `logical`, `historical`, `moral`, `scientific`,
  `textual`, `emotional`.
- `citations` — list of embedded claim-level citations (Qur'an, hadith,
  scholars, books) when extractable.
- `contains_image` / `image_count` / `image_alt_text` — image bookkeeping.
- `review_status` — `auto`, `reviewed`, or `excluded`.
- `ingestion_metadata` — provenance object with fetch/parse times and parser
  version.

### 8.3 Validation rules
- `record_id` must be a valid UUID string.
- `source_id` must exist in the source registry.
- `title` and `content` must be non-empty after whitespace normalization.
- `url` must be a valid HTTP(S) URL or `null` for local PDFs.
- At least one of `url` or `book_id` must be present.
- `review_status` defaults to `auto` unless explicitly excluded.


## 9. Code skeletons

The snippets below are starting points, not final implementations. Adapt names,
selectors, and error handling to the real source.


### 9.1 Chunker class
```python
class AnswerChunker:
    def __init__(self, max_chars: int, overlap_chars: int):
        self.max_chars = max_chars
        self.overlap_chars = overlap_chars

    def chunk(self, record: SourceRecord) -> list[SourceRecord]:
        if len(record.content) <= self.max_chars:
            return [record]
        pieces = self._split_by_headings(record.content)
        if all(len(p) <= self.max_chars for p in pieces):
            return [self._child(record, p, i) for i, p in enumerate(pieces)]
        # fallback to paragraph windows
        ...
```


### 9.4 Shared utility pattern
```python
from pathlib import Path
from islamic_qna_poc.core.fetcher import Fetcher
from islamic_qna_poc.models import SourceRecord, IngestionMetadata


def safe_text(element) -> str:
    'Return cleaned inner text or empty string.'
    return " ".join(element.get_text(strip=True).split()) if element else ""


def deterministic_id(source_id: str, url: str, fragment: str = "") -> str:
    import uuid
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{source_id}:{url}:{fragment}"))
```

### 9.5 Error-handling pattern
```python
from loguru import logger

def parse_one(self, raw: bytes, url: str) -> list[SourceRecord]:
    try:
        soup = BeautifulSoup(raw, "lxml")
    except Exception as exc:
        logger.error("parse_failed", url=url, error=str(exc))
        return []
    title = safe_text(soup.find("h1"))
    if not title:
        logger.warning("missing_title", url=url)
    # ... continue parsing defensively
```


## 10. Configuration

### 10.1 Environment variables
| Variable | Default | Purpose |
|----------|---------|---------|
| `QNA_SPIDER_RAW_DIR` | `data/raw` | Root for immutable downloads. |
| `QNA_SPIDER_PARSED_DIR` | `data/parsed` | Root for parsed JSONL. |
| `QNA_SPIDER_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`. |
| `QNA_SPIDER_RATE_LIMIT_RPS` | `1.0` | Requests per second ceiling. |
| `QNA_SPIDER_MAX_RETRIES` | `3` | Exponential-backoff retry count. |
| `QNA_SPIDER_USER_AGENT` | `qna-rag-spider/bot (...)` | User-Agent header. |

| `QNA_SPIDER_CHUNK_MAX_CHARS` | `2000` | Target chunk size. |
| `QNA_SPIDER_CHUNK_OVERLAP_CHARS` | `200` | Overlap size. |
| `QNA_SPIDER_CHUNK_BY_HEADINGS` | `true` | Prefer heading splits. |


### 10.2 Source registry entry (config.py)
```python
SOURCE_REGISTRY = {
    # add or update the entry for this step
    "<source_id>": {
        "tier": "A",  # or "B"/"C"
        "type": "website_qa",  # or "website_article", "html_book", ...
        "language": "ar",
        "start_urls": ["https://example.com/start/"],
        "rate_limit_rps": 1.0,
        "enabled": True,
    }
}
```

### 10.3 Runtime switches
- `--limit N` — stop after N records (for dry runs).
- `--use-cache-only` — never fetch; parse only what is already cached.
- `--force-refresh` — ignore cache and re-fetch all start URLs.
- `--output <path>` — override default JSONL output path.


## 11. Acceptance criteria


- [ ] No chunk exceeds configured max size by more than 20%.
- [ ] Every chunk retains parent metadata and citations.
- [ ] Chunk IDs are deterministic.
- [ ] Records validate.
- [ ] Manual review of 20 chunks shows coherent argument units.


### 11.2 Hard gates (must all pass)
- [ ] `pytest` passes without errors.
- [ ] `ruff check src tests` passes.
- [ ] `ruff format --check src tests` passes.
- [ ] Every output record validates against `SourceRecord`.
- [ ] No unhandled exceptions crash the CLI for any fixture URL.
- [ ] Logs contain counts for discovered, parsed, and failed items.

### 11.3 Soft gates (should pass)
- [ ] 100% of sample records have correct provenance metadata.
- [ ] Arabic text is visually correct when reopened in a UTF-8 editor.
- [ ] Re-running the step produces deterministic record IDs.
- [ ] Manual spot-check of 10 records shows no obvious parsing defects.


## 12. Testing approach

### 12.1 Unit tests

- Test heading split on fixture with multiple h2s.
- Test paragraph split with overlap.
- Test that short records pass through unchanged.
- Test citation preservation.


### 12.2 Integration tests
- Run the spider against the live source with `--limit 10`.
- Verify that 10 records are produced and all validate.
- Check that raw cache files are created under `data/raw/<source_id>/`.
- Re-run with `--use-cache-only` and confirm no network requests are made.

### 12.3 Manual review
- Open `data/parsed/<source_id>.jsonl` and inspect 10 random records.
- Confirm `title`, `content`, `url`, and `canonical_question` look correct.
- Flag any garbled Arabic, missing authors, or broken citations.

### 12.4 Regression prevention
- Commit cached fixtures for at least two representative pages.
- Add a test that re-parses the fixture and asserts expected field values.
- Update fixtures whenever the source layout changes.

### 12.5 Commands
```bash
# run unit tests for this step
pytest tests/spiders/test_<source_id>.py -v

# run the spider with a small limit
python -m islamic_qna_poc crawl <source_id> --limit 10

# inspect parsed output
python scripts/inspect_parsed.py data/parsed/<source_id>.jsonl
```


## 13. Risks & mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|

| Chunk splits mid-argument | Medium | High | Prefer headings; review samples. |
| Chunk IDs collide | Low | Medium | Use deterministic suffix. |
| Overlap duplicates citations | Low | Low | Acceptable; citations copied. |

| Site layout changes | Medium | Medium | Small isolated spider; cached fixtures make regressions easy to fix. |
| Rate limiting or 403 block | Medium | High | Respect `robots.txt`; use Playwright only when needed; pause on blocks. |
| Arabic encoding issues | Medium | High | Force UTF-8; verify visually; fallback to OCR for PDFs. |
| Dependency drift | Low | Medium | Pin versions in `pyproject.toml`; use lock file. |
| LLM accidentally used for extraction | Low | High | Code-review checklist; fail CI if LLM called in spider modules. |
| Duplicate records across sources | Medium | Medium | Normalizer dedups by content hash (Step 17). |

### 13.2 Escalation triggers
- If the source returns >10% errors, stop and investigate before a full run.
- If a `403` or `CAPTCHA` appears, pause and ask the brother for cooperation
  or a data dump.
- If a parser produces records with empty `content` for known-good pages,
  the selector logic is wrong.


## 14. Rollback plan

If this step goes wrong, use the following rollback procedure.

1. **Stop the running spider** with `Ctrl-C` or `TaskStop`.
2. **Identify the bad output** by timestamp:
   ```bash
   ls -lt data/parsed/<source_id>*.jsonl
   ```
3. **Move or delete the bad JSONL** (keep a copy for forensics):
   ```bash
   mv data/parsed/<source_id>.jsonl data/parsed/<source_id>_bad_$(date +%s).jsonl
   ```
4. **Clear the cache only if the raw bytes are corrupt** (rare); normally keep
   raw cache and fix the parser:
   ```bash
   rm -rf data/raw/<source_id>/<specific-bad-url-hash>/
   ```
5. **Revert code changes** with Git:
   ```bash
   git checkout -- src/islamic_qna_poc/spiders/<source_id>.py
   ```
6. **Re-run the step** and verify acceptance criteria.
7. **Document the failure** in `docs/troubleshooting.md` (Step 20).


## 15. Example commands

### 15.1 Install / setup
```bash
cd /home/ansary/ISLAMIC/qna/qna-rag-spider
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
playwright install  # if needed
```

### 15.2 Run the step

```bash
python -m islamic_qna_poc chunk   data/parsed/*.jsonl data/generated/*.jsonl   --output data/generated/chunks.jsonl
```


### 15.3 Inspect results
```bash
# count records
wc -l data/parsed/<source_id>.jsonl

# pretty-print first record
python - <<'PY'
import json
with open("data/parsed/<source_id>.jsonl") as f:
    rec = json.loads(f.readline())
print(json.dumps(rec, ensure_ascii=False, indent=2))
PY

# check for validation errors
wc -l data/parsed/<source_id>_errors.jsonl

# view recent logs
tail -n 100 data/logs/<source_id>_*.log
```

### 15.4 Lint / test
```bash
ruff check src tests
ruff format --check src tests
pytest tests/ -v
```


## 16. Notes & open questions


- The methodology emphasizes chunking by argumentative unit. Headings are the
  best proxy when available.
- If a paragraph split breaks a hadith citation, consider moving the citation
  to the chunk that contains the claim.
- Keep a mapping from chunk to parent for traceability.


### 16.2 Conventions to remember
- Always use `pathlib.Path`, never raw string paths.
- Always preserve Arabic text direction; do not strip diacritics.
- Always tag the source tier (`A`, `B`, or `C`) in every record.
- Always record the parser version in `ingestion_metadata`.

### 16.3 Useful references
- Master plan: `plans/spider-man-vision-hercules.md`
- Questions for the brother: `plans/questions.md`
- Coding conventions: `AGENTS.md`
- Unified schema: `src/islamic_qna_poc/models.py`


## 17. Downstream dependencies


- Output feeds Step 17 and Step 18.
- Chunks are the final retrieval objects.


### 17.2 Contract with downstream steps
- Downstream steps assume this step's JSONL is valid and sorted by discovery
  order (any order is acceptable, but stable ordering helps diffing).
- Downstream steps assume `record_id` is deterministic and stable across runs.
- Downstream steps assume `review_status=excluded` records are safe to ignore.
- If this step's output schema changes, update the normalizer in Step 17 and
  regenerate `normalized.jsonl`.

