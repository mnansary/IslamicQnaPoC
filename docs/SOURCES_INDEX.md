# Sources Index

This file is the master catalog of every source the pipeline knows about. For
each source we track:

- **Category** — the six categories defined by the stakeholder.
- **Source ID** — the internal identifier used in code and CLI.
- **Type** — website article, website Q&A, HTML book, PDF book, etc.
- **Language** — `ar`, `en`, or `mixed`.
- **Tier** — A (coverage/objection map), B (argumentative depth), C (authoritative grounding; out of scope here).
- **Tech stack** — how the site is built and how we scrape it.
- **Status** — whether a spider exists, is blocked, or is planned.
- **Sample command** — how to run it.

## Categories

| # | Category | Description |
|---|---|---|
| 1 | Articles about specific subjects / rebuttals | Long-form articles; title is usually the central claim or question. |
| 2 | Real Q&A on websites | Question + answer format, sometimes image-only answers must be skipped. |
| 3 | HTML Islamic encyclopedia Q&A | Shamela-style online reader, question/answer per page. |
| 4 | Books with similar Q&A structure as PDF | PDF books where headings map to questions. |
| 5 | Argumentative books (not Q&A) | Long prose under headings; headings turned into canonical questions and content chunked. |
| 6 | PDFs for RAG | Long chapters / concepts; split into chunks and embedded. |

## Source table

| Category | Source ID | Type | Lang | Tier | Tech / Blocking | Status | Sample command |
|---|---|---|---|---|---|---|---|
| 1 | `almohaweron` | website_article | ar | B | WordPress, static httpx OK | ✅ Implemented | `qna-poc crawl almohaweron --limit 10` |
| 1 | `sapience` | website_article | en | B | WordPress + BeTheme; direct httpx 403; Playwright + cookies needed; SiteGround CAPTCHA risk | ✅ Implemented | `qna-poc crawl sapience --slow --resume --limit 5` |
| 2 | `basaer` | website_qa | ar | A | Static HTML book, 3 parts, 122 pages | ✅ Implemented | `qna-poc crawl basaer --limit 10` |
| 2 | `icraa` | website_qa | en | A | WordPress Astra + Elementor; 403; headed helper available | ✅ Implemented | `qna-poc crawl icraa --slow --resume --limit 10` |
| 2 | `callingchristians` | website_qa | en | B | WordPress FAQ archive | ✅ Implemented | `qna-poc crawl callingchristians --limit 10` |
| 2 | `calltomonotheism` | website_qa | en | B | Static HTML, category tree | ✅ Implemented | `qna-poc crawl calltomonotheism --limit 10` |
| 3 | `shamela_146418` | html_book | ar | A | Shamela AJAX reader (`/ajax/pageContent/<book>/<page>`) | ✅ Implemented | `qna-poc crawl shamela_146418 --slow` |
| 5 | `shamela_21506` | html_book | ar | B | Same AJAX reader; headings → QA | ✅ Implemented | `qna-poc crawl shamela_21506 --slow` |
| 5 | `shamela_170` | html_book | ar | B | Same AJAX reader; headings → QA | ✅ Implemented | `qna-poc crawl shamela_170 --slow` |
| 3/5/6 | `shamela_<id>` | html_book / pdf_book | ar | A/B | Any Shamela book can be added by ID | ✅ Supported | `qna-poc add-shamela 12345` |
| 4/6 | Local PDF books | pdf_book | ar/en | B/C | PyMuPDF / pdfplumber / OCR fallback | 🚧 Planned | `scripts/pdf_pipeline.py` (future) |

## Source tiers explained

Tiers come from the methodology note (`Islamic_Shubuhat_RAG_Methodology_Note.pdf`):

- **Tier A — Coverage / objection map:** discover variants, terminology,
  citations, response angles. Examples: `basaer`, `shamela encyclopedia`,
  `icraa`.
- **Tier B — Argumentative depth:** premise-level reasoning, philosophy,
  history, Western framing, counter-objections. Examples: `almohaweron`,
  `sapience`, `callingchristians`, `calltomonotheism`, argumentative Shamela
  books.
- **Tier C — Authoritative grounding:** Qur'an, authenticated hadith, tafsir,
  Sunni aqidah/fiqh references, Dorar. These sources are out of scope for the
  scraper unless explicitly provided as PDFs.

## Pre-configured vs. dynamic Shamela books

The registry in `src/islamic_qna_poc/config.py` starts with three Shamela books:

- `shamela_146418` — encyclopedia Q&A (Tier A).
- `shamela_21506` — argumentative book (Tier B).
- `shamela_170` — argumentative book (Tier B).

You can add any other Shamela book by ID:

```bash
# One-off
qna-poc add-shamela 12345

# Bulk via env
SHAMELA_BOOK_IDS=123,456,789 qna-poc crawl-all --slow
```

You can also download the full Shamela catalog, filter it, and crawl the
selection:

```bash
python scripts/shamela_catalog.py          # data/generated/shamela_catalog.json
python scripts/shamela_select_books.py     # data/generated/shamela_selected.json
python scripts/shamela_crawl_selected.py --slow --resume
```

## PDF sources (future)

The stakeholder mentioned PDF books in categories 4 and 6. These are not yet
implemented. The planned approach is:

1. Place PDFs in `data/raw/pdfs/<source_id>/`.
2. Run `scripts/pdf_pipeline.py` to extract text (PyMuPDF → pdfplumber → OCR).
3. Detect headings and split into sections / chunks.
4. Emit `SourceRecord` objects with `source_type="pdf_book"` or
   `source_type="pdf_rag_chunk"`.

See `docs/FUTURE_PIPELINE.md` for the full plan.

## Next sources to add

Priority order (based on stakeholder messages):

1. Local PDFs shared by the stakeholder (categories 4 and 6).
2. Additional Shamela books discovered through the catalog filter.
3. Any new websites the stakeholder shares.
