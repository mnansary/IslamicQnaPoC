# Exporting Browser Cookies for Blocked Sites

Some hosts (e.g. SiteGround) serve a CAPTCHA/robot challenge when automated
scrapers hit them from a data-center IP. If you can open the site normally in
your browser, you can export your session cookies and let the spider use them.

## Option 1: Cookie-Editor extension (recommended)

1. Install **Cookie-Editor** for Chrome/Firefox/Edge.
2. Visit the target site in your browser, e.g.:
   - https://www.sapienceinstitute.org/essays-and-articles/
   - https://icraa.org/our-articles/
3. Click the Cookie-Editor icon → **Export** → choose **JSON** format.
4. Save the file as:
   - `data/cookies/sapience_cookies.json`
   - `data/cookies/icraa_cookies.json`

Example valid JSON shape (array of cookie objects):

```json
[
  {
    "name": "wordpress_test_cookie",
    "value": "WP+Cookie+check",
    "domain": ".sapienceinstitute.org",
    "path": "/",
    "expires": 1234567890,
    "httpOnly": false,
    "secure": true,
    "sameSite": "Lax"
  }
]
```

## Option 2: Browser DevTools

1. Open the site in your browser.
2. Press F12 → **Application** (Chrome/Edge) or **Storage** (Firefox) → **Cookies**.
3. Right-click the cookie list → **Copy all as cURL** or export manually.
4. Convert to the JSON array format above and save.

## Using the cookies

Set the path in `.env` or pass it for a single command:

```bash
# .env
COOKIES_JSON_PATH=data/cookies/sapience_cookies.json

# Then crawl
qna-poc crawl sapience --slow --resume
```

Or import first (the command copies and validates the file):

```bash
qna-poc import-cookies data/cookies/sapience_cookies.json --source sapience
COOKIES_JSON_PATH=data/cookies/sapience_cookies.json qna-poc crawl sapience --slow --resume
```

## If cookies still fail

1. Make sure you export cookies **after** the site loads fully in your browser.
2. Some sites tie the session to your IP; cookies alone may not work if the spider runs from a different network.
3. Use `PERSISTENT_CONTEXT_DIR=data/browser_profile` so Playwright keeps the session warm across runs.
4. As a last resort, save each article page manually (e.g. with a browser extension like "Save Page WE") and place the `.html` files in a directory for future ingestion support.
