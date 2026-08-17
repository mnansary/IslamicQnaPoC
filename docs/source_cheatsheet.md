# Source Cheatsheet

Quick reference for every source spider.

For detailed technical documentation, sample JSON records, and blocker
mitigations for each source, see `docs/sources/<source_id>.md` and the master
table in `docs/SOURCES_INDEX.md`.

## Global env vars
- `SLOW_MODE=true` — switch sensitive sources to very slow delays.
- `REQUEST_DELAY_SECONDS=3.0` — default delay.
- `SLOW_MODE_DELAY_SECONDS=10.0` — delay for sensitive sources in slow mode.
- `SHAMELA_DELAY_SECONDS=2.0` — delay between Shamela AJAX pages.
- `PLAYWRIGHT_EXTRA_WAIT_MS=5000` — extra wait after page load.
- `COOKIES_JSON_PATH=data/cookies/<source>_cookies.json` — browser cookies.
- `PERSISTENT_CONTEXT_DIR=data/browser_profile` — reuse Playwright profile.
- `SHAMELA_MAX_PAGES=` — leave empty for unlimited; set a number to cap.
- `SHAMELA_BOOK_IDS=123,456` — add more Shamela book IDs.
- `SHAMELA_KEYWORDS=رد,شبهات` — override default catalog filter keywords.

## CLI flags
- `--slow`, `-s` — use slow-mode delays.
- `--resume`, `-r` — skip URLs already in parsed output.
- `--force`, `-f` — clear cached errors and re-fetch.
- `--headed` — run Playwright in a visible browser window.

## Example commands
```bash
# Slow, resumable full crawl of a blocked site
qna-poc crawl sapience --slow --resume --limit 10

# Full Shamela book (no page cap)
qna-poc crawl shamela_146418 --slow

# Clear cached CAPTCHA responses then retry
qna-poc clear-cache sapience
qna-poc crawl sapience --slow --force

# Headed browser for manual CAPTCHA solving
qna-poc crawl icraa --slow --headed

# Discover, filter, and crawl Shamela books
python scripts/shamela_catalog.py
python scripts/shamela_select_books.py
python scripts/shamela_crawl_selected.py --slow --resume
```

## `almohaweron`
- **URL:** https://almohaweron.co/criticism/
- **Type:** WordPress article archive (Arabic).
- **Discovery:** Paginates `/criticism/page/N/` until no new article links.
- **Parsing:** `h1.post-title`, `div.entry-content`.
- **Rerun:** `qna-poc crawl almohaweron --limit 10`
- **Notes:** Titles are usually the article's central question.

## `sapience`
- **URL:** https://www.sapienceinstitute.org/essays-and-articles/
- **Type:** WordPress + BeTheme (English); direct httpx is 403.
- **Discovery:** Paginates `/essays-and-articles/page/N/`.
- **Parsing:** Falls back through `div.post-content`, `div.entry-content`, `<main>`, `<article>`.
- **Rerun:** `qna-poc crawl sapience --slow --resume --limit 5`
- **Notes:** Requires Playwright. Use `--slow` (15 s delays) and browser cookies (`COOKIES_JSON_PATH`) if SiteGround CAPTCHA appears.

## `basaer`
- **URL:** https://basaer.shuounislamiya.org/index.html
- **Type:** Static HTML book, 3 parts, 122 Q&A pages.
- **Discovery:** Parses index + part indices for `pages/partX/qN.html`.
- **Parsing:** `div.article-number`, `h1.article-title`, `div.article-content`, `div.footnotes-section`.
- **Rerun:** `qna-poc crawl basaer --limit 10`
- **Notes:** Footnotes appended as a "References" section.

## `icraa`
- **URL:** https://icraa.org/our-articles/
- **Type:** WordPress Astra + Elementor article index.
- **Discovery:** Parses `/our-articles/` for article slugs.
- **Parsing:** `div.elementor-widget-theme-post-content`, `<main>` fallback.
- **Rerun:** `qna-poc crawl icraa --slow --resume --limit 10`
- **Notes:** Title is often the question/claim being answered. If SiteGround CAPTCHA appears, use the headed script: `python scripts/crawl_icraa_headed.py` (opens a real browser window and waits for you to solve the challenge).

## `callingchristians`
- **URL:** https://callingchristians.com/faqs/
- **Type:** WordPress FAQ archive.
- **Discovery:** `/faqs/` archive + pagination.
- **Parsing:** `h1.entry-title`, `div.entry-content`.
- **Rerun:** `qna-poc crawl callingchristians --limit 10`
- **Notes:** Image-only answers are flagged with `review_status=excluded`.

## `calltomonotheism`
- **URL:** https://www.call-to-monotheism.com/refutations_
- **Type:** Static HTML site with category pages.
- **Discovery:** Recursively follows `/refuting_*` category pages; collects article slugs.
- **Parsing:** `title`, first large `<font>` heading, `div.esbModtx` content.
- **Rerun:** `qna-poc crawl calltomonotheism --limit 10`
- **Notes:** Links mix `http` and `https`; normalized to `https://www.call-to-monotheism.com`.

## Shamela books

### Discovering and selecting books
```bash
python scripts/shamela_catalog.py          # full catalog -> data/generated/shamela_catalog.json
python scripts/shamela_select_books.py     # filtered -> data/generated/shamela_selected.json
```

### Crawling selected books
```bash
python scripts/shamela_crawl_selected.py --slow --resume
```

### Adding one book by ID
```bash
qna-poc add-shamela 12345
# or via .env
SHAMELA_BOOK_IDS=123,456,789 qna-poc crawl-all --slow
```

### Pre-configured sources
- `shamela_146418` — encyclopedia Q&A
- `shamela_21506` — argumentative book
- `shamela_170` — argumentative book

Raw API JSON saved to `data/raw/shamela/<book_id>/page_<id>.json`. Default is no page cap; set `SHAMELA_MAX_PAGES=N` to limit.
