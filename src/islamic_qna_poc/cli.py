"""Command-line interface for IslamicQnaPoC."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from loguru import logger

from islamic_qna_poc.config import SOURCE_REGISTRY, SourceConfig, settings
from islamic_qna_poc.core.cache import DiskCache
from islamic_qna_poc.core.normalizer import Normalizer
from islamic_qna_poc.core.parser import BaseSpider
from islamic_qna_poc.models import SpiderResult

app = typer.Typer(help="Ingestion pipeline for Islamic Q&A / shubuhat RAG sources")


def _configure_logging() -> None:
    import sys

    logger.remove()
    logger.add(sys.stderr, level=settings.log_level)


def _write_result(result: SpiderResult, source_id: str, *, append: bool = False) -> None:
    parsed_dir = settings.parsed_dir
    parsed_dir.mkdir(parents=True, exist_ok=True)
    out_path = parsed_dir / f"{source_id}.jsonl"
    err_path = parsed_dir / f"{source_id}_errors.jsonl"
    mode = "a" if append else "w"
    with (
        out_path.open(mode, encoding="utf-8") as out,
        err_path.open(mode, encoding="utf-8") as err,
    ):
        for record in result.records:
            out.write(record.model_dump_json(ensure_ascii=False) + "\n")
        for error in result.errors:
            err.write(json.dumps(error, ensure_ascii=False) + "\n")
    logger.info(
        "Wrote {records} records and {errors} errors for {source}",
        records=len(result.records),
        errors=len(result.errors),
        source=source_id,
    )


@app.command()
def crawl(
    source: str = typer.Argument(..., help="Source ID to crawl"),
    limit: int | None = typer.Option(None, "--limit", "-l", help="Max items to crawl"),
    slow: bool = typer.Option(False, "--slow", "-s", help="Use slow-mode delays"),
    resume: bool = typer.Option(False, "--resume", "-r", help="Resume from existing parsed output"),
    force: bool = typer.Option(False, "--force", "-f", help="Ignore cache and re-fetch"),
    headed: bool = typer.Option(False, "--headed", help="Run Playwright in visible window"),
) -> None:
    """Crawl a single source."""
    _configure_logging()
    if source not in SOURCE_REGISTRY:
        typer.echo(f"Unknown source: {source}. Available: {list(SOURCE_REGISTRY.keys())}", err=True)
        raise typer.Exit(code=1)

    if slow:
        settings.slow_mode = True
    if headed:
        settings.playwright_headless = False

    spider = BaseSpider.from_registry(source)
    if force:
        spider.fetcher.cache.clear_errors()

    result = spider.run(limit=limit, resume=resume)
    _write_result(result, source, append=resume)
    typer.echo(
        f"Crawled {source}: {len(result.records)} records, {len(result.errors)} errors"
    )


@app.command()
def crawl_all(
    limit: int | None = typer.Option(None, "--limit", "-l", help="Per-source max items"),
    sources: str | None = typer.Option(None, "--sources", help="Comma-separated source IDs"),
    slow: bool = typer.Option(False, "--slow", "-s", help="Use slow-mode delays"),
    resume: bool = typer.Option(False, "--resume", "-r", help="Resume each source from existing output"),
    force: bool = typer.Option(False, "--force", "-f", help="Ignore cache and re-fetch"),
    headed: bool = typer.Option(False, "--headed", help="Run Playwright in visible window"),
) -> None:
    """Crawl all registered sources."""
    _configure_logging()
    if slow:
        settings.slow_mode = True
    if headed:
        settings.playwright_headless = False
    source_ids = sources.split(",") if sources else list(SOURCE_REGISTRY.keys())
    for source in source_ids:
        source = source.strip()
        if source not in SOURCE_REGISTRY:
            logger.warning("Skipping unknown source {source}", source=source)
            continue
        try:
            spider = BaseSpider.from_registry(source)
            if force:
                spider.fetcher.cache.clear_errors()
            result = spider.run(limit=limit, resume=resume)
            _write_result(result, source, append=resume)
        except Exception as exc:
            logger.error("Source {source} failed: {exc}", source=source, exc=exc)


@app.command()
def normalize() -> None:
    """Normalize and deduplicate parsed records."""
    _configure_logging()
    normalizer = Normalizer()
    output = normalizer.run()
    typer.echo(f"Normalized records written to {output}")


@app.command()
def report() -> None:
    """Print a quick summary of parsed data."""
    _configure_logging()
    parsed_dir = settings.parsed_dir
    total_records = 0
    total_errors = 0
    by_source: dict[str, int] = {}
    for path in sorted(parsed_dir.glob("*.jsonl")):
        if path.name.endswith("_discovered.jsonl"):
            continue
        count = sum(1 for _ in path.open("r", encoding="utf-8") if _.strip())
        if path.name.endswith("_errors.jsonl"):
            total_errors += count
            continue
        total_records += count
        by_source[path.stem] = count
    typer.echo("=== Ingestion summary ===")
    typer.echo(f"Total records: {total_records}")
    typer.echo(f"Total errors:  {total_errors}")
    typer.echo("By source:")
    for source, count in sorted(by_source.items()):
        typer.echo(f"  {source}: {count}")


@app.command()
def clear_cache(
    target: str = typer.Argument("all", help="Source ID, domain, or 'all'"),
) -> None:
    """Remove cached error/CAPTCHA responses (or all cache for a source/domain)."""
    _configure_logging()
    cache = DiskCache(settings.raw_cache_dir)
    if target == "all":
        removed = cache.clear()
    elif target.startswith("http") or "." in target:
        # Domain prefix: remove entries whose URL contains the domain.
        removed = 0
        for url in cache.list_keys():
            if target in url:
                cache._path(url).unlink(missing_ok=True)
                cache._meta_path(url).unlink(missing_ok=True)
                removed += 1
    else:
        # Source ID: remove entries whose URL matches the source's start URL domain.
        config = SOURCE_REGISTRY.get(target)
        if not config:
            typer.echo(f"Unknown source: {target}", err=True)
            raise typer.Exit(code=1)
        from urllib.parse import urlparse

        domain = urlparse(config.start_url).netloc
        removed = 0
        for url in cache.list_keys():
            if domain in url:
                cache._path(url).unlink(missing_ok=True)
                cache._meta_path(url).unlink(missing_ok=True)
                removed += 1
    typer.echo(f"Cleared {removed} cached entries for '{target}'")


@app.command()
def import_cookies(
    path: str = typer.Argument(..., help="Path to Netscape/JSON cookie file"),
    source: str | None = typer.Option(None, "--source", help="Source ID to associate cookies with"),
) -> None:
    """Validate and copy a cookie file into the project cookie directory."""
    _configure_logging()
    src = Path(path)
    if not src.exists():
        typer.echo(f"Cookie file not found: {path}", err=True)
        raise typer.Exit(code=1)
    try:
        data = json.loads(src.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            typer.echo("Cookie JSON must be a list of cookie objects", err=True)
            raise typer.Exit(code=1)
    except json.JSONDecodeError as exc:
        typer.echo(f"Invalid JSON: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    cookie_dir = Path("data/cookies")
    cookie_dir.mkdir(parents=True, exist_ok=True)
    dest = cookie_dir / (f"{source}_cookies.json" if source else "cookies.json")
    dest.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    typer.echo(f"Cookies imported to {dest}")


@app.command()
def add_shamela(
    book_id: str = typer.Argument(..., help="Shamela book ID to add"),
    tier: str = typer.Option("B", "--tier", help="Source tier (A/B/C)"),
) -> None:
    """Register an additional Shamela book ID and crawl it."""
    _configure_logging()
    from islamic_qna_poc.config import SOURCE_REGISTRY
    from islamic_qna_poc.spiders import REGISTRY

    source_id = f"shamela_{book_id}"
    if source_id in SOURCE_REGISTRY:
        typer.echo(f"{source_id} is already registered")
        raise typer.Exit(code=0)

    config = SourceConfig(
        source_id=source_id,
        source_type="html_book",
        tier=tier,
        start_url=f"https://shamela.ws/book/{book_id}/1",
        language="ar",
        delay_seconds=2.0,
        slow_mode_delay_seconds=3.0,
        notes="Added via add-shamela command.",
    )
    SOURCE_REGISTRY[source_id] = config
    REGISTRY[source_id] = REGISTRY["shamela_146418"]

    spider = BaseSpider.from_registry(source_id)
    result = spider.run()
    _write_result(result, source_id)
    typer.echo(f"Added and crawled {source_id}: {len(result.records)} records")


if __name__ == "__main__":
    app()
