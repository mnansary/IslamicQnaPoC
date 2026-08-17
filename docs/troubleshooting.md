# Troubleshooting

For source-specific scraping notes and anti-blocking guidance, see
`docs/SCRAPING_NOTES.md` and `docs/sources/<source_id>.md`.

## 403 / blocked by a site
- The spider automatically falls back to Playwright for `httpx` 403/429/503 errors.
- Some hosts (e.g. SiteGround) serve a CAPTCHA/robot challenge to Playwright as well (`sapience`, `icraa`). Once triggered, that IP is blocked for a while. Options:
  1. Run with `--slow` (15 s delays) and `--force` to clear cached CAPTCHA pages.
  2. Use a visible browser and solve the challenge manually:
     ```bash
     qna-poc crawl icraa --slow --headed
     # or
     python scripts/crawl_icraa_headed.py
     ```
  3. Export cookies from your own browser and set `COOKIES_JSON_PATH` (see `docs/cookie_export_guide.md`).
  4. Ask the site owner for a data dump / XML export / sitemap.
  5. Scrape from a residential IP or a whitelisted session.
- Increase `REQUEST_DELAY_SECONDS` in `.env`.

## Playwright not installed
```bash
playwright install chromium
```

## Empty parsed output
- Check `data/parsed/<source>_errors.jsonl`.
- The site's HTML structure may have changed; update the CSS selectors in the spider.
- Verify the cache is not stale: `rm -rf data/raw/<domain>`.

## Arabic PDF text is garbled
- `pymupdf` and `pdfplumber` may fail on scanned or old-encoded PDFs.
- Install Tesseract Arabic data:
  ```bash
  sudo apt-get install tesseract-ocr-ara
  ```
- The PDF pipeline will fall back to OCR automatically.

## Shamela spider fetches too many pages / times out
- By default the spider follows the whole book. Set `SHAMELA_MAX_PAGES` in `.env` to cap the run:
  ```bash
  SHAMELA_MAX_PAGES=50 qna-poc crawl shamela_146418
  ```
- Each AJAX request is delayed by `SHAMELA_DELAY_SECONDS` (default 2 s). Use `--slow` for 3 s.
- For a full book ingestion run it overnight or split by page ranges (future enhancement).
- Raw API responses are saved to `data/raw/shamela/<book_id>/page_<id>.json`.

## Duplicate records
- The normalizer drops exact content duplicates by SHA-256 hash.
- Near-duplicates require manual review or fuzzy matching (future work).

## Out of memory during embedding
- Reduce batch size in `core/qdrant_cli.py`.
- Use a smaller embedding model or CPU offloading.

## Resuming a long crawl
- Discovery URLs are saved to `data/parsed/<source>_discovered.jsonl`.
- Progress is saved to `data/parsed/<source>_progress.json` after every URL.
- To resume from where it stopped:
  ```bash
  qna-poc crawl sapience --slow --resume
  ```
- The normalizer reads all `data/parsed/*.jsonl` files, so partial runs can be normalized at any time.

## Running tests
```bash
source .venv/bin/activate
ruff check .
pytest
```
- Add a fixture under `tests/fixtures/` and a parser test under `tests/spiders/` for every new spider.

## How to add a new source
1. Copy `src/islamic_qna_poc/spiders/_template.py` (to be created) and rename.
2. Implement `discover()` and `parse()`.
3. Register in `src/islamic_qna_poc/spiders/__init__.py`.
4. Add an entry in `src/islamic_qna_poc/config.py` `SOURCE_REGISTRY`.
5. Add a cached fixture test.
