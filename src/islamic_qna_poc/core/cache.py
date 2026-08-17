"""Disk cache for raw HTTP responses and PDF downloads."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger
from pydantic import BaseModel, Field


class CacheEntry(BaseModel):
    url: str
    cached_at: datetime
    content_type: str | None = None
    headers: dict[str, str] = Field(default_factory=dict)
    status_code: int | None = None


class DiskCache:
    """Simple content-addressable disk cache.

    Files are stored under ``base_dir`` using a SHA-256 hash of the URL.
    """

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _key(self, url: str) -> str:
        return hashlib.sha256(url.encode("utf-8")).hexdigest()

    def _path(self, url: str) -> Path:
        key = self._key(url)
        return self.base_dir / key[:2] / key

    def _meta_path(self, url: str) -> Path:
        return self._path(url).with_suffix(".json")

    def get(self, url: str) -> tuple[bytes, CacheEntry] | None:
        path = self._path(url)
        meta_path = self._meta_path(url)
        if not path.exists() or not meta_path.exists():
            return None
        try:
            entry = CacheEntry.model_validate_json(meta_path.read_text(encoding="utf-8"))
        except Exception:
            logger.warning("Corrupt cache meta for {url}; ignoring", url=url)
            return None
        content = path.read_bytes()
        logger.debug("Cache hit for {url}", url=url)
        return content, entry

    def set(
        self,
        url: str,
        content: bytes,
        *,
        headers: dict[str, str] | None = None,
        status_code: int | None = None,
        content_type: str | None = None,
    ) -> None:
        path = self._path(url)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        entry = CacheEntry(
            url=url,
            cached_at=datetime.now(UTC),
            headers=headers or {},
            status_code=status_code,
            content_type=content_type,
        )
        self._meta_path(url).write_text(
            entry.model_dump_json(indent=2),
            encoding="utf-8",
        )

    def clear(self) -> int:
        removed = 0
        for f in self.base_dir.rglob("*"):
            if f.is_file():
                f.unlink()
                removed += 1
        return removed

    def clear_errors(self) -> int:
        """Remove cached entries that are HTTP errors or CAPTCHA pages."""
        removed = 0
        for meta in self.base_dir.rglob("*.json"):
            if not meta.name.endswith(".json"):
                continue
            try:
                entry = CacheEntry.model_validate_json(meta.read_text(encoding="utf-8"))
            except Exception:
                continue
            data_path = meta.with_suffix("")
            is_error = entry.status_code and entry.status_code >= 400
            is_captcha = False
            if data_path.exists():
                try:
                    text = data_path.read_text(encoding="utf-8", errors="ignore").lower()
                    is_captcha = "captcha" in text or "sgcaptcha" in text or "robot challenge" in text
                except Exception:
                    pass
            if is_error or is_captcha:
                meta.unlink(missing_ok=True)
                data_path.unlink(missing_ok=True)
                removed += 1
        return removed

    def list_keys(self) -> list[str]:
        keys: list[str] = []
        for meta in self.base_dir.rglob("*.json"):
            try:
                entry = CacheEntry.model_validate_json(meta.read_text(encoding="utf-8"))
                keys.append(entry.url)
            except Exception:
                continue
        return keys
