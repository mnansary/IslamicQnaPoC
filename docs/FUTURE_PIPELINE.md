# Future Pipeline

This document describes the planned phases after the initial scraping PoC.
The current repository (Phase 1) focuses on collecting and normalizing data.
Phases 2–5 add LLM-based generation, chunking, embedding, and Qdrant upload.

## Phase 1: Ingest & normalize ✅ in progress

**Goal:** Collect every agreed source into a clean, unified, deduplicated
JSONL.

**Deliverables:**

- Spiders for all website sources.
- Shamela catalog + bulk crawl support.
- Raw cache, parsed JSONL, normalized JSONL.
- Per-source technical documentation.

**Entry points:**

```bash
qna-poc crawl <source>
qna-poc crawl-all
qna-poc normalize
qna-poc report
```

## Phase 2: PDF ingestion

**Goal:** Process local PDFs in categories 4 and 6.

**Approach:**

1. Place PDFs under `data/raw/pdfs/<source_id>/`.
2. Create `src/islamic_qna_poc/spiders/pdf.py` with a `PdfSpider`.
3. Extraction order:
   - `pymupdf` for text + bounding boxes.
   - `pdfplumber` fallback for table-like layouts.
   - OCR (`pytesseract` + `pdf2image`) for scanned pages.
4. Detect headings by font size / bold styling.
5. Emit `SourceRecord` with:
   - `source_type="pdf_book"` for heading-based Q&A sections.
   - `source_type="pdf_rag_chunk"` for long RAG chunks.

**CLI:**

```bash
qna-poc crawl-pdf <source_id> --dir data/raw/pdfs/<source_id>
```

## Phase 3: QA generation & heading-to-question

**Goal:** Turn titles/headings into canonical questions and long content into
focused Q&A pairs.

**When to generate questions:**

| Source type | Generation rule |
|---|---|
| `website_qa` | Title is already the question; minimal or no LLM needed. |
| `website_article` | Title is treated as the question; optional LLM to rephrase. |
| `html_book` / `pdf_book` headings | LLM turns each heading into 1–3 questions. |
| `pdf_rag_chunk` | LLM generates a question that the chunk answers. |

**Output:** new records in `data/generated/qa_pairs.jsonl`:

```json
{
  "qa_id": "...",
  "source_record_id": "...",
  "question": "What is the Islamic view on ...?",
  "answer": "Generated or extracted answer...",
  "context": "Long original content...",
  "citations": [...]
}
```

**LLM policy:**

- Use LLM only to rephrase headings into questions or split long text.
- Never invent citations.
- Never grade hadith authenticity.
- Keep original text as `context` for fact-checking.

## Phase 4: Chunking

**Goal:** Split long answers into citation-rich chunks suitable for vector
search.

**Strategies:**

- Heading-based splits for books and articles.
- Paragraph-based splits with overlap for prose.
- Citation-aware splits: keep a citation with the sentence that uses it.
- Maximum chunk size: e.g. 512 tokens (configurable).

**Output:** `data/generated/chunks.jsonl`:

```json
{
  "chunk_id": "...",
  "source_record_id": "...",
  "qa_id": "...",
  "text": "chunk text...",
  "start_page": 12,
  "end_page": 13,
  "citations": [...]
}
```

## Phase 5: Embeddings & Qdrant upload

**Goal:** Generate dense vectors and upload to Qdrant for RAG retrieval.

**Steps:**

1. Load embedding model (default:
   `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`).
2. Embed questions and chunks separately:
   - `question_vectors` collection — query by user question.
   - `chunk_vectors` collection — retrieve evidence chunks.
3. Payload includes:
   - `record_id`, `source_id`, `url`, `title`, `canonical_question`
   - `citations`
   - `review_status`
   - `language`
4. Upload in batches to `http://localhost:6333` (or configured `QDRANT_URL`).

**CLI:**

```bash
qna-poc embed --collection qna_rag
qna-poc upload --collection qna_rag
```

## Phase 6: Review workflow

**Goal:** Human oversight before auto-generated content reaches production.

- Records with `review_status=excluded` (image-only, parse errors) go to a
  review queue.
- A simple CSV/JSON editor in `data/review/` lets reviewers flip status.
- LLM-generated QAs are marked `review_status=auto` until sampled.

## Phase 7: Evaluation

**Goal:** Measure retrieval quality.

- Build a small evaluation set of known questions and expected source URLs.
- Run `tests/eval/` scripts to compute:
  - Recall@k
  - Mean reciprocal rank (MRR)
  - Citation presence in retrieved chunks

## Suggested execution order

1. Finish current website + Shamela scraping (Phase 1).
2. Collect PDFs from the stakeholder and implement Phase 2.
3. Run QA generation on `html_book` and `pdf_book` headings (Phase 3).
4. Chunk all long-form content (Phase 4).
5. Embed and upload to Qdrant (Phase 5).
6. Add review workflow and evaluation (Phases 6–7).

## Technology choices to confirm

| Decision | Current default | Open question |
|---|---|---|
| Embedding model | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | Is this sufficient for Arabic theological vocabulary? |
| Chunk size | 512 tokens | Should answers be one chunk or split? |
| LLM provider | OpenAI (`gpt-4o-mini`) | Does the stakeholder have API budget / prefer local model? |
| Qdrant deployment | Local Docker | Cloud Qdrant or self-hosted? |
| PDF OCR language | Arabic (`ara`) | Is Tesseract Arabic data installed? |

These questions are tracked in `plans/questions.md`.
