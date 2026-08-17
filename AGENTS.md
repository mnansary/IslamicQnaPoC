# AGENTS.md — IslamicQnaPoC

## 1. Project purpose

Ingest Islamic apologetic sources (websites, HTML books, PDF books) into a
structured, citation-rich knowledge base for an evidence-first RAG system for
Islamic shubuhat (doubts/objections).

## 2. Source tiers (from `Islamic_Shubuhat_RAG_Methodology_Note.pdf`)

- **Tier A — Coverage / objection map:** discover variants, terminology,
  citations, response angles. Examples: `basaer`, `shamela encyclopedia`,
  `icraa`.
- **Tier B — Argumentative depth:** premise-level reasoning, philosophy,
  history, Western framing, counter-objections. Examples: `almohaweron`,
  `sapience`, `callingchristians`, `calltomonotheism`, argumentative Shamela
  books.
- **Tier C — Authoritative grounding:** Qur'an, authenticated hadith, tafsir,
  Sunni aqidah/fiqh references, Dorar. These sources are out of scope for this
  scraper unless explicitly provided.

## 3. Tech stack

- Python 3.11+
- `playwright` for JS-heavy sites
- `httpx` for static / API requests
- `beautifulsoup4` / `lxml` for HTML parsing
- `pydantic` v2 for schemas and config
- `typer` for CLI
- `loguru` for logging
- `qdrant-client` for vector store
- `pymupdf` / `pdfplumber` / `pytesseract` for PDFs
- `sentence-transformers` or OpenAI for embeddings
- `pytest` + `ruff`

## 4. Code conventions

- Type-hint all public functions.
- One file per spider under `src/islamic_qna_poc/spiders/`.
- Every spider inherits from `BaseSpider` and implements:
  - `discover() -> list[str]`
  - `parse(raw: bytes | Path, url: str) -> list[SourceRecord]`
- Use `pathlib.Path`, not string paths.
- No hardcoded secrets; read from `Settings` (env + `.env`).
- Log every HTTP status, parse count, and error with `loguru`.
- Prefer deterministic IDs:
  `uuid.uuid5(NAMESPACE_DNS, f"{source_id}:{url}:{fragment}")`.
- Keep parsers defensive: if a field is missing, record `null`, never crash.
- Arabic text: normalize whitespace, preserve direction markers, do not strip
  diacritics.
- JSONL is the default interchange format; every line must validate against the
  current Pydantic schema.

## 5. Data rules

- Raw downloads are immutable. Never edit `data/raw/` by hand.
- Parsed output is JSONL, one record per line.
- Every record must have provenance metadata (URL, book, chapter, page,
  edition, ingestion date).
- Image-only answers are flagged, not silently dropped.
- Do not store full images in the vector DB; store alt text and URLs.
- Deduplicate by content hash before upload.

## 6. Scraping ethics

- Check `/robots.txt` before bulk crawl; if disallowed, stop and notify.
- Rate limit: default 1 req/s, max 3 req/s per domain.
- User-Agent:
  `IslamicQnaPoC/bot (+https://github.com/mnansary/IslamicQnaPoC; research ingestion)`.
- Respect 429 / blocks: exponential backoff, then stop and notify.
- Do not hotlink images; do not republish raw source text publicly.
- Cache aggressively so reruns do not hammer origin servers.

## 7. Testing

- Every spider has a unit test using a cached fixture in `tests/fixtures/`.
- Run `pytest` before pushing.
- Run `ruff check .` and `ruff format --check .` before pushing.
- Integration tests use cached raw HTML, not live sites, by default.

## 8. LLM usage policy

LLM is allowed only for:

- turning section headings into canonical questions,
- splitting long answers into argumentative chunks,
- tagging objection type / audience,
- generating counter-objection drafts for review.

LLM is **not** allowed for:

- primary HTML/PDF extraction,
- inventing citations,
- grading hadith.

## 9. Review workflow

- Records with `review_status=auto` may be used for RAG after QA sampling.
- Records with `review_status=excluded` are never uploaded.
- A human reviewer can change status in `data/review/` CSV/JSON.
- Any record with `contains_image=True` and few text tokens should default to
  `review_status=excluded` until reviewed.

## 10. Security

- No API keys, passwords, or tokens in source files.
- Load secrets from environment variables or `.env` (never commit `.env`).
- Do not log full URLs with API keys or session tokens.
