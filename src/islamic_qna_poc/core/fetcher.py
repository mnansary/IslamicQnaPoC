"""HTTP fetcher with caching, retries, and Playwright fallback."""

from __future__ import annotations

import asyncio
import contextlib
import json
import random
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from loguru import logger
from playwright.async_api import async_playwright
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from islamic_qna_poc.config import settings
from islamic_qna_poc.core.cache import DiskCache


class FetchError(Exception):
    pass


class Fetcher:
    """Fetch URLs using httpx by default; Playwright for JS-heavy pages."""

    def __init__(
        self,
        *,
        cache: DiskCache | None = None,
        user_agent: str | None = None,
        delay_seconds: float | None = None,
        max_retries: int | None = None,
        use_playwright: bool = False,
        playwright_headless: bool | None = None,
        jitter: bool = True,
    ) -> None:
        self.cache = cache or DiskCache(settings.raw_cache_dir)
        self.user_agent = user_agent or settings.user_agent
        self.delay_seconds = delay_seconds if delay_seconds is not None else settings.request_delay_seconds
        self.max_retries = max_retries if max_retries is not None else settings.max_retries
        self.use_playwright = use_playwright
        self.playwright_headless = (
            playwright_headless if playwright_headless is not None else settings.playwright_headless
        )
        self.jitter = jitter
        self._last_request_time: dict[str, float] = {}
        self._cookies: list[dict[str, Any]] | None = self._load_cookies()

    @staticmethod
    def _load_cookies() -> list[dict[str, Any]] | None:
        path = settings.cookies_json_path
        if not path:
            return None
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
            if isinstance(data, dict) and "cookies" in data:
                return data["cookies"]  # type: ignore[return-value]
            logger.warning("Unexpected cookie JSON shape in {path}", path=path)
            return None
        except Exception as exc:
            logger.warning("Could not load cookies from {path}: {exc}", path=path, exc=exc)
            return None

    def _rate_limit(self, domain: str) -> None:
        now = time.monotonic()
        last = self._last_request_time.get(domain, 0.0)
        elapsed = now - last
        delay = self.delay_seconds
        if self.jitter:
            delay = delay * (1 + random.uniform(0, 0.3))
        if elapsed < delay:
            sleep_for = delay - elapsed
            logger.debug("Rate-limiting {domain} for {sleep:.2f}s", domain=domain, sleep=sleep_for)
            time.sleep(sleep_for)
        self._last_request_time[domain] = time.monotonic()

    @retry(
        retry=retry_if_exception_type((httpx.HTTPError,)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def _httpx_get(self, url: str) -> tuple[bytes, dict[str, Any]]:
        headers = {
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "DNT": "1",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        }
        with httpx.Client(timeout=30, follow_redirects=True, headers=headers) as client:
            resp = client.get(url)
            resp.raise_for_status()
            return resp.content, {
                "status_code": resp.status_code,
                "headers": dict(resp.headers),
                "content_type": resp.headers.get("content-type"),
            }

    async def _playwright_get(self, url: str) -> tuple[bytes, dict[str, Any]]:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.playwright_headless)

            context_kwargs: dict[str, Any] = {
                "viewport": {"width": 1280, "height": 800},
                "user_agent": self.user_agent,
            }

            persistent_dir = settings.persistent_context_dir
            if persistent_dir:
                persistent_path = Path(persistent_dir)
                persistent_path.mkdir(parents=True, exist_ok=True)
                context = await p.chromium.launch_persistent_context(
                    str(persistent_path),
                    headless=self.playwright_headless,
                    **context_kwargs,
                )
            else:
                context = await browser.new_context(**context_kwargs)

            page = await context.new_page()
            try:
                domain = urlparse(url).netloc
                if domain:
                    cookies = [{"name": "bust", "value": "1", "domain": domain, "path": "/"}]
                    if self._cookies:
                        cookies.extend(self._cookies)
                    await context.add_cookies(cookies)

                resp = await page.goto(url, wait_until="domcontentloaded", timeout=60000)

                extra_wait = settings.playwright_extra_wait_ms
                if extra_wait > 0:
                    await asyncio.sleep(extra_wait / 1000)

                # Light human-like scroll.
                try:
                    await page.evaluate("window.scrollBy(0, window.innerHeight / 3)")
                    await asyncio.sleep(0.5)
                    await page.evaluate("window.scrollBy(0, window.innerHeight / 3)")
                    await asyncio.sleep(0.5)
                except Exception:
                    pass

                html = ""
                for attempt in range(3):
                    try:
                        await page.wait_for_load_state("networkidle", timeout=20000)
                        html = await page.content()
                        break
                    except Exception as pw_exc:
                        logger.debug(
                            "Playwright content attempt {attempt} failed for {url}: {exc}",
                            attempt=attempt + 1,
                            url=url,
                            exc=pw_exc,
                        )
                        await asyncio.sleep(2)
                if not html:
                    raise FetchError(f"Unable to retrieve Playwright content for {url}")

                # Detect robot/CAPTCHA pages and fail loudly so the caller can retry later.
                lower_html = html.lower()
                if "sgcaptcha" in lower_html or "robot challenge" in lower_html or "captcha" in lower_html:
                    raise FetchError(f"CAPTCHA/robot challenge blocked {url}")

                status = resp.status if resp else 200
                return html.encode("utf-8"), {
                    "status_code": status,
                    "headers": {},
                    "content_type": "text/html",
                }
            finally:
                await context.close()
                await browser.close()

    def fetch(
        self,
        url: str,
        *,
        force: bool = False,
        use_playwright: bool | None = None,
    ) -> tuple[bytes, dict[str, Any]]:
        """Fetch a URL, using cache unless ``force`` is True."""
        use_pw = use_playwright if use_playwright is not None else self.use_playwright
        if not force:
            cached = self.cache.get(url)
            if cached is not None:
                content, entry = cached
                # Never serve a cached error or CAPTCHA as a successful response.
                is_error = entry.status_code and entry.status_code >= 400
                is_captcha = False
                with contextlib.suppress(Exception):
                    is_captcha = "captcha" in content.decode("utf-8", errors="ignore").lower()
                if is_error or is_captcha:
                    logger.debug("Ignoring cached error/CAPTCHA for {url}", url=url)
                else:
                    return content, {
                        "status_code": entry.status_code,
                        "headers": entry.headers,
                        "content_type": entry.content_type,
                        "cached": True,
                    }

        domain = urlparse(url).netloc or url.split("/")[2]
        self._rate_limit(domain)

        if use_pw:
            logger.info("Fetching (Playwright) {url}", url=url)
            content, meta = asyncio.run(self._playwright_get(url))
        else:
            logger.info("Fetching (httpx) {url}", url=url)
            try:
                content, meta = self._httpx_get(url)
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code in (403, 429, 503):
                    logger.warning(
                        "httpx failed with {code} for {url}; will try Playwright",
                        code=exc.response.status_code,
                        url=url,
                    )
                    return self.fetch(url, force=True, use_playwright=True)
                raise FetchError(f"HTTP {exc.response.status_code} for {url}") from exc
            except Exception as exc:
                raise FetchError(f"Failed to fetch {url}: {exc}") from exc

        self.cache.set(
            url,
            content,
            headers=meta.get("headers"),
            status_code=meta.get("status_code"),
            content_type=meta.get("content_type"),
        )
        meta["cached"] = False
        return content, meta

    def fetch_file(self, url: str, *, force: bool = False) -> Path:
        """Download a file (e.g. PDF) to the raw cache and return its path."""
        content, meta = self.fetch(url, force=force)
        # Store with a file extension when possible
        ext = ".bin"
        ct = (meta.get("content_type") or "").lower()
        if "pdf" in ct:
            ext = ".pdf"
        elif "html" in ct:
            ext = ".html"
        key = self.cache._key(url)
        path = self.cache.base_dir / key[:2] / f"{key}{ext}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path
