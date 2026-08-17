# Plans Directory

This directory contains detailed step-by-step plans created during the early
phase of the project. They predate the repository rename from
`qna-rag-spider` to `IslamicQnaPoC`, so some paths and package names inside the
step files still reference the old name. The concepts and tasks are still
valid; simply read `IslamicQnaPoC` / `islamic_qna_poc` wherever you see
`qna-rag-spider` / `qna_rag_spider`.

## Current canonical references

- Repository name: `IslamicQnaPoC`
- Python package: `islamic_qna_poc`
- CLI command: `qna-poc`
- GitHub URL: `https://github.com/mnansary/IslamicQnaPoC`

## Files

- `questions.md` — questions to ask the stakeholder before committing to deep
  implementation work.
- `step-01.md` through `step-22.md` — sequential implementation plans covering
  setup, source spiders, normalization, QA generation, chunking, embeddings,
  and deployment.

## Status

Steps 1 and 2 are largely complete (project setup, documentation, initial
spiders, normalization). Later steps (PDF ingestion, QA generation, embeddings,
Qdrant upload) are planned and documented in `docs/FUTURE_PIPELINE.md`.
