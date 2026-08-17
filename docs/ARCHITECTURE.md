# Architecture

This document explains how the code is organized and why. It is meant for
anyone who needs to extend the pipeline or debug it.

## High-level design goals

1. **One framework, many small spiders.** Each source has its own parser, but
   all share caching, retries, output schema, and CLI.
2. **LLM only for generation.** Never use an LLM as the primary HTML/PDF
   extractor.
3. **Immutable raw cache.** Re-runs are cheap and reviewable.
4. **Schema-first.** Every record is a Pydantic model.
5. **Respectful scraping.** Rate limits, identifiable user-agent, and human
   intervention for CAPTCHAs.

## Module map

```
src/islamic_qna_poc/
├── __init__.py
├── cli.py              # Typer CLI: crawl, normalize, report, clear-cache, etc.
├── config.py           # Pydantic Settings + SOURCE_REGISTRY
├── models.py           # Pydantic schemas: SourceRecord, Citation, etc.
├── core/
│   ├── cache.py        # DiskCache: content-addressable raw response store
│   ├── fetcher.py      # Fetcher: httpx + Playwright fallback
│   ├── normalizer.py   # Normalizer: unify + deduplicate parsed JSONL
│   └── parser.py       # BaseSpider abstract class + helper functions
├── spiders/
│   ├── __init__.py     # REGISTRY mapping source_id -> spider class
│   ├── almohaweron.py
│   ├── basaer.py
│   ├── callingchristians.py
│   ├── calltomonotheism.py
│   ├── icraa.py
│   ├── sapience.py
│   └── shamela.py
└── generators/         # Future: heading-to-QA, chunker
    └── __init__.py
```

## `config.py`

`Settings` loads environment variables from `.env` and exposes every tunable
parameter (delays, Qdrant URL, embedding model, cookie path, etc.). It also
creates the `data/*` directories on startup.

`SOURCE_REGISTRY` maps every `source_id` to a `SourceConfig` with metadata:
start URL, language, tier, delay, and whether Playwright is required.

Additional Shamela books are registered at import time from `SHAMELA_BOOK_IDS`.

## `models.py`

Defines the canonical data model:

- `SourceRecord` — one unit of ingested knowledge.
- `Citation` — extracted reference.
- `IngestionMetadata` — provenance.
- `SpiderResult` — parser return type (records + errors + discovered URLs).

Enums enforce valid values for tiers, content types, review status, audience,
and objection type.

## `core/parser.py`

`BaseSpider` is the contract every spider implements:

```python
class BaseSpider(ABC):
    @abstractmethod
    def discover(self) -> list[str]: ...

    @abstractmethod
    def parse(self, raw: bytes | Path, url: str) -> SpiderResult: ...
```

It also provides:

- `run()` — orchestrates discovery, fetch, parse, progress saving.
- `make_record_id()` — deterministic UUIDv5.
- `make_metadata()` — builds `IngestionMetadata`.
- `_save_raw()` / `_save_discovered()` / `_save_progress()` — persistence.
- `_enrich_record()` — heuristic audience/objection-type detection and
  image-only exclusion.

`from_registry()` instantiates the right spider class from `source_id`.

## `core/fetcher.py`

`Fetcher` is the HTTP layer:

- Default transport is synchronous `httpx`.
- If `use_playwright=True` or a 403/429/503 occurs, it falls back to
  Playwright.
- Playwright path uses `async_playwright`, launches Chromium, sets viewport and
  user-agent, adds cookies, waits for `domcontentloaded`, then `networkidle`.
- Detects `sgcaptcha` / `robot challenge` / `captcha` and raises `FetchError`.
- Rate limits per domain with optional jitter.
- Caches every successful response in `DiskCache`.

## `core/cache.py`

`DiskCache` stores raw responses content-addressably:

- Key = SHA-256 of URL.
- Files stored under `data/raw/<key[:2]>/<key>`.
- Metadata JSON stores URL, timestamp, status code, headers, content type.
- `clear_errors()` removes cached 4xx/5xx and CAPTCHA pages so retries fetch
  fresh content.

## `core/normalizer.py`

`Normalizer` reads every `data/parsed/*.jsonl`, validates against
`SourceRecord`, drops duplicates, detects language, and writes:

- `data/normalized/normalized.jsonl`
- `data/normalized/normalization_report.json`
- `data/normalized/normalized_by_source.json`

Deduplication key = `(source_id, url, sha256(content))`.

## `spiders/`

Each spider is a small class inheriting from `BaseSpider`.

### Common pattern

```python
class ExampleSpider(BaseSpider):
    source_id = "example"

    def discover(self) -> list[str]:
        ...  # return list of URLs

    def parse(self, raw: bytes, url: str) -> SpiderResult:
        ...  # return SpiderResult with SourceRecord(s)
```

### Special cases

- `shamela.py` handles all Shamela books. It parses the AJAX JSON response,
  follows `nextId` pagination, and saves raw API responses under
  `data/raw/shamela/<book_id>/page_<id>.json`.
- `sapience.py` and `icraa.py` rely on Playwright because direct HTTP is
  blocked.

## `cli.py`

Typer CLI commands:

- `crawl <source>` — single source.
- `crawl-all` — all registered sources.
- `normalize` — unify + deduplicate.
- `report` — count records per source.
- `clear-cache` — remove cached error/CAPTCHA responses.
- `import-cookies` — validate and copy a cookie JSON file.
- `add-shamela <book_id>` — register and crawl one Shamela book.

## `scripts/`

Standalone helpers that are not part of the CLI:

- `shamela_catalog.py` — download full Shamela catalog.
- `shamela_select_books.py` — filter catalog by keywords.
- `shamela_crawl_selected.py` — bulk crawl selected books.
- `crawl_icraa_headed.py` — headed ICRAA crawler with manual CAPTCHA wait.
- `run_all.sh` / `run_source.sh` — bash wrappers.

## Data flow (detailed)

```
┌─────────────┐
│ SOURCE_REGISTRY│
└──────┬──────┘
       │
       ▼
┌─────────────┐     discover()     ┌─────────────┐
│ BaseSpider  │ ─────────────────> │ URL list    │
│ from_registry│                    └──────┬──────┘
└──────┬──────┘                             │
       │                                    │ for each url
       │ fetch()                            ▼
       ├─────────────────────────────> ┌─────────────┐
       │                                 │   Fetcher   │
       │                                 │  httpx / PW │
       │                                 └──────┬──────┘
       │                                        │
       │ save raw                                 │ cache
       ▼                                          ▼
┌─────────────┐                           ┌─────────────┐
│ data/raw/   │                           │  DiskCache  │
└──────┬──────┘                           └─────────────┘
       │
       │ parse()
       ▼
┌─────────────┐
│ SpiderResult│
│ records[]   │
│ errors[]    │
└──────┬──────┘
       │
       ▼
┌─────────────────┐
│ data/parsed/    │
│ <source>.jsonl  │
└─────────────────┘
```

After all sources are parsed:

```
data/parsed/*.jsonl  ──>  Normalizer  ──>  data/normalized/normalized.jsonl
```

## Extending the pipeline

### Add a new website source

1. Create `src/islamic_qna_poc/spiders/<source>.py`.
2. Inherit `BaseSpider`, set `source_id`, implement `discover()` and `parse()`.
3. Add class to `src/islamic_qna_poc/spiders/__init__.py` `REGISTRY`.
4. Add `SourceConfig` to `src/islamic_qna_poc/config.py` `SOURCE_REGISTRY`.
5. Add a fixture + test in `tests/spiders/test_<source>.py`.
6. Document in `docs/sources/<source>.md`.

### Add a new Shamela book

No code change needed; use the CLI or env var:

```bash
qna-poc add-shamela 12345
# or
SHAMELA_BOOK_IDS=123,456 qna-poc crawl-all --slow
```

### Add PDF sources

See `docs/FUTURE_PIPELINE.md`. The planned design is a new `PdfSpider` that
reads local files from `data/raw/pdfs/<source_id>/` and emits `SourceRecord`
objects.

## Configuration precedence

1. Environment variables (highest)
2. `.env` file
3. Pydantic defaults in `Settings`

Example:

```bash
REQUEST_DELAY_SECONDS=5.0 qna-poc crawl sapience --slow
```

overrides both `.env` and the default.

## Logging

`loguru` is used everywhere. The CLI configures stderr logging at the level set
by `LOG_LEVEL` (default `INFO`). Every fetch, parse, and error is logged with
contextual variables.

## Testing strategy

- Unit tests for each spider use cached HTML fixtures in `tests/fixtures/`.
- Integration tests use the real fetcher against cached raw data, not live
  sites, by default.
- Run `ruff check .` and `pytest` before pushing.
