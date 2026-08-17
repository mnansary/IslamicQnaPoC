# IslamicQnaPoC

Modular ingestion pipeline for Islamic Q&A, rebuttal articles, and argumentative
books. Turns websites, HTML books, and PDF books into a structured,
citation-rich, chunked knowledge base ready for evidence-first RAG on Islamic
*shubuhat* (doubts/objections).

This repository is the **proof-of-concept / data-collection phase**. It focuses
on reliably scraping every agreed source, persisting raw data, normalizing it
into one schema, and documenting the technical details of each source so the
pipeline can be extended later.

---

## Table of contents

- [Quick start](#quick-start)
- [Project layout](#project-layout)
- [Supported sources](#supported-sources)
- [Installation](#installation)
- [CLI commands](#cli-commands)
- [How data flows](#how-data-flows)
- [Adding a new source](#adding-a-new-source)
- [Respectful scraping policy](#respectful-scraping-policy)
- [Troubleshooting](#troubleshooting)
- [Documentation](#documentation)

---

## Quick start

```bash
# 1. Clone and enter the repo
git clone https://github.com/mnansary/IslamicQnaPoC.git
cd IslamicQnaPoC

# 2. Create a virtual environment and install dependencies
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
playwright install chromium

# 3. Copy and edit environment variables
cp .env.example .env
# edit .env (optional: set cookies path, Qdrant URL, etc.)

# 4. Run a single spider (example: static Arabic Q&A book)
qna-poc crawl basaer --limit 10

# 5. Run a sensitive / blocked source slowly, resuming if interrupted
qna-poc crawl sapience --slow --resume --limit 5

# 6. Crawl every registered source
qna-poc crawl-all

# 7. Normalize and inspect
qna-poc normalize
qna-poc report
```

---

## Project layout

```
IslamicQnaPoC/
├── data/                  # Generated data (gitignored except .gitkeep)
│   ├── raw/               # immutable downloaded HTML/PDF/API responses
│   ├── parsed/            # per-source JSONL records
│   ├── normalized/        # unified schema, deduplicated
│   ├── generated/         # LLM-derived QAs, Shamela catalog/selections
│   ├── embeddings/        # vectors + payloads for Qdrant
│   └── cookies/           # browser cookies exported from your machine
├── src/islamic_qna_poc/
│   ├── core/              # fetcher, cache, parser base, normalizer
│   ├── spiders/           # one module per source
│   ├── generators/        # heading-to-QA, chunker (future)
│   ├── config.py          # Settings + SOURCE_REGISTRY
│   ├── models.py          # Pydantic schemas
│   └── cli.py             # CLI entry point
├── scripts/               # standalone helpers (Shamela catalog, headed crawl)
├── tests/                 # unit + integration tests
├── docs/                  # per-source and technical documentation
│   ├── sources/           # one markdown file per source
│   ├── SOURCES_INDEX.md   # master source table
│   ├── DATA_FORMAT.md     # schema and JSON examples
│   ├── ARCHITECTURE.md    # code architecture
│   ├── SCRAPING_NOTES.md  # anti-blocking playbook
│   └── FUTURE_PIPELINE.md # next phases
├── plans/                 # step-by-step plans and questions.md
├── AGENTS.md              # coding conventions and source tiers
├── .env.example           # env var template
├── .gitignore             # data and secrets are excluded
└── pyproject.toml         # package metadata
```

**Important:** All downloaded data lives under `data/` and is excluded from git.
Only code, docs, tests, and empty `data/**/.gitkeep` placeholders are committed.

---

## Supported sources

| Source | Type | Language | Tier | Notes |
|---|---|---|---|---|
| `almohaweron` | Website articles | AR | B | WordPress criticism archive |
| `sapience` | Website articles | EN | B | Playwright required; SiteGround sensitive |
| `basaer` | Static HTML Q&A book | AR | A | 122 questions across 3 parts |
| `icraa` | Website articles / Q&A | EN | A | Playwright required; headed helper available |
| `callingchristians` | WordPress FAQ archive | EN | B | Flags image-only answers |
| `calltomonotheism` | Static HTML refutations | EN | B | Category tree, old-school HTML |
| `shamela_*` | Online HTML books (AJAX reader) | AR | A/B | Encyclopedia Q&A + argumentative books; full catalog support |

See `docs/SOURCES_INDEX.md` for the full list, and `docs/sources/<source_id>.md`
for the technical scraping details of each source.

---

## Installation

### Requirements

- Python 3.11+
- Linux/macOS (Windows not tested)
- ~4 GB disk space for the full Shamela catalog + raw cache
- Chromium for Playwright (`playwright install chromium`)

### Standard install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
playwright install chromium
```

### Environment variables

Copy `.env.example` to `.env` and edit:

```bash
cp .env.example .env
```

Key variables:

| Variable | Default | Meaning |
|---|---|---|
| `REQUEST_DELAY_SECONDS` | `3.0` | Delay between HTTP requests |
| `SLOW_MODE_DELAY_SECONDS` | `10.0` | Delay when `--slow` is used |
| `SHAMELA_DELAY_SECONDS` | `2.0` | Delay between Shamela AJAX pages |
| `PLAYWRIGHT_EXTRA_WAIT_MS` | `5000` | Extra wait after Playwright page load |
| `COOKIES_JSON_PATH` | `None` | Path to exported browser cookies |
| `PERSISTENT_CONTEXT_DIR` | `None` | Reuse a Playwright browser profile |
| `SHAMELA_MAX_PAGES` | `None` | Cap pages per Shamela book |
| `SHAMELA_BOOK_IDS` | `""` | Comma-separated extra book IDs |

---

## CLI commands

All commands are available through `qna-poc` after installation.

```bash
# Crawl one source
qna-poc crawl basaer --limit 10

# Crawl all registered sources
qna-poc crawl-all

# Crawl only selected sources
qna-poc crawl-all --sources sapience,icraa --slow --resume

# Normalize and deduplicate parsed records
qna-poc normalize

# Print summary of parsed data
qna-poc report

# Clear cached error / CAPTCHA responses for a source or domain
qna-poc clear-cache sapience
qna-poc clear-cache all

# Import browser cookies
qna-poc import-cookies ~/Downloads/sapience_cookies.json --source sapience

# Add and crawl a new Shamela book by ID
qna-poc add-shamela 12345
```

Use `--slow` for sources that block fast requests (`sapience`, `icraa`). Use
`--resume` to skip URLs already present in `data/parsed/<source>.jsonl`. Use
`--headed` (or `scripts/crawl_icraa_headed.py`) to solve a CAPTCHA in a visible
browser window.

---

## How data flows

```
┌─────────────────┐     discover()      ┌─────────────────┐
│  Source site    │ ───────────────────>│  Spider         │
│  / book / PDF   │                     │  (per source)   │
└─────────────────┘                     └────────┬────────┘
                                                 │ fetch()
                                                 ▼
                                          ┌─────────────────┐
                                          │  Raw disk cache │
                                          │  data/raw/      │
                                          └────────┬────────┘
                                                   │ parse()
                                                   ▼
                                          ┌─────────────────┐
                                          │  Parsed JSONL   │
                                          │  data/parsed/   │
                                          └────────┬────────┘
                                                   │ normalize
                                                   ▼
                                          ┌─────────────────┐
                                          │  Normalized     │
                                          │  data/normalized/│
                                          └─────────────────┘
```

1. **Discover** URLs from the source index / archive / catalog.
2. **Fetch** each URL, caching the raw response under `data/raw/`.
3. **Parse** the raw HTML/JSON into `SourceRecord` objects.
4. **Write** one JSONL file per source under `data/parsed/`.
5. **Normalize** all parsed JSONL files into `data/normalized/normalized.jsonl`,
   deduplicating by source + URL + content hash.
6. **Future:** generate QAs / chunks / embeddings and upload to Qdrant.

---

## Adding a new source

1. Create `src/islamic_qna_poc/spiders/<source>.py` inheriting from `BaseSpider`.
2. Implement `discover()` and `parse()`.
3. Add the class to `src/islamic_qna_poc/spiders/__init__.py` `REGISTRY`.
4. Register a `SourceConfig` in `src/islamic_qna_poc/config.py` `SOURCE_REGISTRY`.
5. Add a cached fixture test in `tests/spiders/test_<source>.py`.
6. Document it in `docs/sources/<source>.md`.
7. Update `docs/SOURCES_INDEX.md` and `docs/source_cheatsheet.md`.

---

## Respectful scraping policy

- Default delay is **3 seconds** between requests; `--slow` raises it to 10 s.
- We check site structure and stop when pagination returns empty pages.
- We do not hotlink images or republish raw source text publicly.
- CAPTCHA / robot challenges are treated as a stop signal, not a puzzle to bypass.
- Every raw response is cached so reruns do not hammer origin servers.
- If a site permanently blocks the scraper, we switch to manual export / cookies
  or ask the site owner for a data dump.

---

## Troubleshooting

See `docs/troubleshooting.md` for detailed fixes. Quick hints:

- **403 / blocked:** use `--slow`, export cookies, or use the headed helper.
- **Empty parsed output:** check `data/parsed/<source>_errors.jsonl`.
- **Playwright not installed:** run `playwright install chromium`.
- **Tests fail:** run `pytest` from the repo root with `.venv` activated.

---

## Documentation

- `AGENTS.md` — coding conventions, source tiers, LLM policy.
- `plans/questions.md` — questions to ask stakeholders before deep work.
- `plans/step-NN.md` — detailed per-step plans.
- `docs/SOURCES_INDEX.md` — master table of all sources.
- `docs/sources/<source_id>.md` — per-source technical details and sample JSON.
- `docs/DATA_FORMAT.md` — Pydantic schema, field meanings, JSON examples.
- `docs/ARCHITECTURE.md` — code architecture and design decisions.
- `docs/SCRAPING_NOTES.md` — anti-blocking, cookies, CAPTCHA handling.
- `docs/FUTURE_PIPELINE.md` — QA generation, chunking, embeddings, Qdrant.
- `docs/source_cheatsheet.md` — quick CLI reference.
- `docs/troubleshooting.md` — common failures and fixes.
- `docs/cookie_export_guide.md` — how to export browser cookies.

---

## License

MIT.
