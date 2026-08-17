# Scraping Notes

Practical anti-blocking, CAPTCHA, and cookie guidance for collecting data
without hammering origin servers.

## General rules

- **Default delay:** 3 seconds between requests.
- **Slow mode:** 10 seconds (`--slow` or `SLOW_MODE=true`).
- **Jitter:** requests are delayed by `delay * (1 + random(0, 0.3))`.
- **User-Agent:** a real browser string by default. Do not change to a
  suspicious value.
- **Cache everything:** raw responses are saved so reruns do not re-download.
- **Stop on CAPTCHA:** we do not try to bypass CAPTCHAs automatically.

## Per-source sensitivity

| Source | Transport | Sensitivity | Recommended command |
|---|---|---|---|
| `almohaweron` | httpx | Low | `qna-poc crawl almohaweron` |
| `basaer` | httpx | Low | `qna-poc crawl basaer` |
| `callingchristians` | httpx | Low | `qna-poc crawl callingchristians` |
| `calltomonotheism` | httpx | Low | `qna-poc crawl calltomonotheism` |
| `sapience` | Playwright | High | `qna-poc crawl sapience --slow --resume --limit 5` |
| `icraa` | Playwright | Very high | `python scripts/crawl_icraa_headed.py --limit 10` |
| `shamela_*` | httpx API | Low | `qna-poc crawl shamela_146418 --slow` |

## Using cookies

For sites where the stakeholder can browse manually but the scraper is blocked,
export cookies from the browser and reuse them.

### Export cookies

1. Install a cookie exporter extension (e.g. Cookie-Editor, Get cookies.txt).
2. Export as **JSON array** of cookie objects for the target domain.
3. Save to `data/cookies/<source>_cookies.json`.

### Import cookies via CLI

```bash
qna-poc import-cookies ~/Downloads/sapience_cookies.json --source sapience
```

### Use cookies

```bash
COOKIES_JSON_PATH=data/cookies/sapience_cookies.json \
  qna-poc crawl sapience --slow --resume --limit 5
```

The fetcher injects all cookies for the target domain into the Playwright
context.

## Persistent browser profile

To reuse a logged-in browser session across runs:

```bash
PERSISTENT_CONTEXT_DIR=data/browser_profile \
  qna-poc crawl sapience --slow --resume --limit 5
```

The browser profile directory is gitignored.

## Headed mode

Headed mode opens a real browser window. It is useful when:

- A CAPTCHA must be solved manually.
- You want to verify that the page renders correctly.
- Headless Playwright is detected and blocked.

```bash
qna-poc crawl icraa --slow --headed --resume --limit 10

# Or the dedicated ICRAA helper
python scripts/crawl_icraa_headed.py --limit 10
```

The ICRAA helper waits up to 5 minutes for you to solve a CAPTCHA before
continuing.

## Clearing bad cache

If a site served a CAPTCHA page that was cached, clear it before retrying:

```bash
# Clear only error/CAPTCHA entries for one source
qna-poc clear-cache sapience

# Clear everything
qna-poc clear-cache all

# Clear by domain
qna-poc clear-cache sapienceinstitute.org
```

## Handling blocks

### HTTP 403 from httpx

The fetcher automatically retries with Playwright for 403/429/503.

### CAPTCHA / robot challenge

The fetcher detects `sgcaptcha`, `robot challenge`, and `captcha` strings and
raises `FetchError`. Options:

1. Run with `--slow` and `--force`.
2. Use cookies from a real browser session.
3. Use headed mode and solve manually.
4. Ask the site owner for a data dump / sitemap / XML export.

### IP-based blocking

If the origin blocks the scraper's IP entirely:

- Stop scraping that source.
- Use the stakeholder's residential connection with cookies.
- Request a whitelist or data export.

We do not rotate proxies or use residential proxy networks without explicit
approval.

## Shamela-specific notes

- The AJAX endpoint `https://shamela.ws/ajax/pageContent/<book>/<page>` has no
  known rate limit, but we delay 2 s per request by default.
- Large books should be crawled in batches or overnight.
- Use `SHAMELA_MAX_PAGES` to cap during testing:
  ```bash
  SHAMELA_MAX_PAGES=50 qna-poc crawl shamela_146418 --slow
  ```
- The full catalog can be downloaded once and filtered locally; no need to
  scrape the catalog repeatedly.

## Resuming interrupted crawls

Every spider saves progress to `data/parsed/<source>_progress.json` after each
URL. To resume:

```bash
qna-poc crawl sapience --slow --resume --limit 5
```

The spider skips URLs already present in `data/parsed/<source>.jsonl`.

## Monitoring a long crawl

Tail the logs:

```bash
tail -f data/*.log
```

Or run via `nohup`:

```bash
nohup qna-poc crawl-all --slow > crawl.log 2>&1 &
```

## What NOT to do

- Do not remove rate limits to "finish faster".
- Do not use a headless browser with a suspicious user-agent.
- Do not attempt to bypass CAPTCHAs with solving services.
- Do not publish raw source text publicly.
- Do not hotlink images; record alt text and URLs only.
