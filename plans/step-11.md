# Step 11 — Spider: Shamela HTML encyclopedia (book/146418)

> **Master plan reference:** Section 4, Step 11
> **Status:** AUTO
> **Estimated effort:** 2 days
> **Owner:** ingestion engineer
> **Last updated:** 2026-08-12


## 1. Purpose & one-sentence goal

Iterate through the Shamela online reader for book 146418, extract Arabic text per page, detect question/answer boundaries, and produce page-provenanced records.

This step is a self-contained deliverable. When it is finished, the repository
should contain the artifacts listed in Section 8, the acceptance criteria in
Section 11 should be met, and the next step in the manifest should be unblocked.


## 2. Scope

### 2.1 In scope

- Iterate pages from `https://shamela.ws/book/146418/1` upward.
- Detect the last page from navigation or by HTTP 404/empty response.
- Extract Arabic text per page.
- Detect Q&A boundaries by headings or markers (e.g. "س:", "ج:").
- Store `book_id=146418`, `page_number`, and `chapter` if available.
- Map to `source_id=shamela_146418`, `source_type=html_book`,
  `source_tier=A`, `language=ar`.
- Write `data/parsed/shamela_146418.jsonl`.


### 2.2 Out of scope (defer to later steps)

- No other Shamela books (Step 12).
- No PDF or EPUB download.
- No LLM question generation yet.


### 2.3 Boundaries & interfaces
- Inputs come only from the paths documented in Section 7.
- Outputs are written only to the paths documented in Section 7.
- No spider or generator may call an LLM unless this step explicitly allows it.
- All code follows the conventions locked in `AGENTS.md` (Step 02).
- All secrets are read from environment variables or `.env`, never hard-coded.


## 3. Prerequisites

### 3.1 Upstream steps that must be complete

- Step 01, 02, 04 complete.
- Fetcher can hit Shamela without being blocked.
- Arabic text renders correctly.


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
| Source | `https://shamela.ws/book/146418/<page>` |
| Tier | A |
| Type | `html_book` |
| Language | Arabic (`ar`) |
| Expected volume | Hundreds of pages |
| Structure | Online reader, one page per URL |

### Observed layout
- URL pattern is `/book/<id>/<page>`.
- Page body contains Arabic text of the book page.
- Navigation links point to next/prev/last page.



## 5. Design decisions

The following decisions are locked for this step. If you want to change one,
update this plan and notify the team before coding.


- Use the URL pattern to generate pages sequentially.
- Stop when a page returns 404, empty body, or the same text as the previous
  page (duplicate end marker).
- Extract the main reader div; remove headers/footers.
- Detect Q&A by markers: Arabic question prefix "س:" and answer prefix "ج:".
- If a single page contains multiple Q&A pairs, split into multiple records.
- If a Q&A spans pages, use the starting page as `page_number` and include
  continuation note in `tags`.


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


1. `ShamelaSpider` knows `book_id=146418`.
2. It starts at page 1 and increments.
3. For each page, fetch HTML, extract text, detect Q&A markers.
4. Build records with page provenance.
5. Stop at end of book.
6. Write JSONL.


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
│   └── spiders/
│       └── shamela.py
├── tests/
│   ├── fixtures/
│   │   ├── shamela_146418_p16.html
│   │   └── shamela_146418_p17.html
│   └── spiders/
│       └── test_shamela.py
└── data/
    ├── raw/
    │   └── shamela_146418/
    └── parsed/
        ├── shamela_146418.jsonl
        └── shamela_146418_errors.jsonl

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
- `book_id` = `"146418"`.
- `page_number` is the Shamela reader page number.
- `canonical_question` extracted when a Q&A marker is found.
- `content_type` = `answer` for the answer portion.
- `section_headings` includes chapter if extracted from page header.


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


### 9.1 Page iterator
```python
class ShamelaSpider(BaseSpider):
    source_id = "shamela_146418"
    source_tier = "A"
    source_type = "html_book"
    book_id = "146418"

    def discover(self) -> list[str]:
        urls = []
        page = 1
        while True:
            url = f"https://shamela.ws/book/{self.book_id}/{page}"
            if not self._page_exists(url):
                break
            urls.append(url)
            page += 1
            if self.max_pages and page > self.max_pages:
                break
        return urls
```

### 9.2 Q&A boundary detection
```python
import re

QA_RE = re.compile(r"(?:س[:\s].*?)(?=
\s*ج[:\s]|$)", re.DOTALL)

def split_qa(self, text: str) -> list[tuple[str, str]]:
    # naive regex; refine with real samples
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

| `SHAMELA_146418_BOOK_ID` | `146418` | Shamela book identifier. |
| `SHAMELA_146418_MAX_PAGES` | `0` (unlimited) | Cap for dry runs. |
| `SHAMELA_RATE_LIMIT_RPS` | `2.0` | Shamela allows slightly faster rate. |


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


- [ ] All pages downloaded and cached.
- [ ] Parsed records carry `book_id` and `page_number`.
- [ ] Q&A records have `canonical_question` and `content`.
- [ ] Records validate.
- [ ] Manual review of 20 pages shows correct Arabic text.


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

- Test page existence detection with mocked responses.
- Test Q&A splitting on fixture text.
- Test page iteration stops at 404.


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

| Shamela blocks scraper | Medium | High | Use respectful rate; pause on blocks. |
| Reader page numbers do not match physical pages | Medium | Low | Document that page_number is reader page. |
| Q&A markers vary | Medium | Medium | Make marker regex configurable. |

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
python -m islamic_qna_poc crawl shamela_146418 --limit 50
python -m islamic_qna_poc crawl shamela_146418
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


- Save raw HTML for every page; re-parsing should not require re-downloading.
- If Shamela changes its URL scheme, update `book_id` handling.
- Arabic text may contain page footnotes; decide whether to include them in
  `content` or `citations`.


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


- Output feeds Step 17.
- This is a Tier A source; high priority for coverage.


### 17.2 Contract with downstream steps
- Downstream steps assume this step's JSONL is valid and sorted by discovery
  order (any order is acceptable, but stable ordering helps diffing).
- Downstream steps assume `record_id` is deterministic and stable across runs.
- Downstream steps assume `review_status=excluded` records are safe to ignore.
- If this step's output schema changes, update the normalizer in Step 17 and
  regenerate `normalized.jsonl`.

