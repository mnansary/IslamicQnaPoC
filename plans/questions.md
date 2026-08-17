# Questions for Muhammed (brother)

## A. Source access & rights
1. Do we have explicit permission to bulk-scrape each of the listed websites?
2. Are any of the sites owned by you or the project? If yes, which ones?
3. Are there any rate limits, API keys, or bot policies we should know about?
4. Are any sources behind login, paywall, or Cloudflare protection?
5. For PDF books in categories 4 and 6: can you provide the actual files or
   download links? Where should they be stored?
6. Are the PDFs OCR’d already, or are they scanned images?
7. For Shamela books: should we scrape the online HTML reader, or do you have
   downloadable EPUB/PDF versions?
8. Do you have a list of all book IDs on Shamela that we should target?
9. Are there any sources where the owner asked us *not* to cache raw HTML?
10. Should we store downloaded raw data inside this repo or on external storage?

## B. Scope & launch
11. What is the exact launch date?
12. Which sources are MVP (must-have at launch) vs stretch?
13. How many total sources do you expect to ingest? (You mentioned 20.)
14. Should we prioritize Arabic or English sources first?
15. Are there sources already ingested elsewhere that we should not duplicate?
16. What does “excellent result” look like for launch? (Coverage count,
    retrieval accuracy, human review pass rate, etc.)
17. Is there a hard deadline for the first working pipeline demo?
18. Which source categories are you most worried about?
19. Should we build a UI/dashboard for browsing ingested records?
20. Who else on the team needs access to the code / data / vector DB?

## C. Output & schema
21. What is the target vector DB: Qdrant Cloud, self-hosted, or another?
22. What is the Qdrant URL / API key / collection name?
23. Which embedding model do you want? (If none, we default to multilingual
    MiniLM.)
24. What vector dimension does that model produce?
25. Do you want hybrid search (dense + sparse/BM25)? If yes, which sparse model?
26. Should each Q&A be one chunk, or should long answers be split?
27. What is the maximum chunk size (tokens/characters)?
28. Should we store the full answer text in the Qdrant payload?
29. Should we generate English translations of Arabic QAs for cross-lingual
    retrieval?
30. Do you need a separate “objection map” index in addition to the Q&A index?

## D. Content policy
31. When an answer is mostly an image, should we skip it, keep alt text, or OCR
    the image?
32. Are there topics or sources that should be excluded entirely?
33. How should we handle weak/disputed hadith citations in sources?
34. Should we preserve the original Arabic diacritics and orthography?
35. How should we handle duplicated content across sources?
36. Should we keep or remove author names / website branding in the text?
37. Should we keep footnotes and references as separate chunks or inline?
38. How should we handle answers that are videos or audio transcripts?
39. Should we tag every record with Sunni scholarly school or leave neutral?
40. Should we mark content as “internal Muslim frame” vs “external skeptic
    frame”?

## E. LLM & cost
41. Which LLM provider should we use for heading-to-QA and chunking?
42. Do you have API keys / budget limits?
43. Is local open-source LLM acceptable for cost control?
44. Do you want the LLM to generate counter-objections, or only structure Q&A?
45. Should the LLM generate hidden premises for each shubha, or only on demand?
46. What is the maximum spend per month on LLM calls you are comfortable with?
47. Should we cache LLM outputs to avoid regenerating the same QAs?
48. Do you want human review before any LLM-generated QA is uploaded?
49. Should the LLM be used to translate Arabic content to English?
50. Should the LLM summarize very long answers before chunking?

## F. Review & quality
51. Who will review generated QAs for doctrinal accuracy?
52. Is there a scholar review workflow?
53. What acceptance criteria define “excellent result” for launch?
54. Do you need a daily/weekly ingestion report?
55. Should we flag records containing image-heavy answers automatically?
56. Should we flag records with weak hadith citations automatically?
57. How do we handle disagreements among Sunni scholars in the source material?
58. Should we include a confidence score on every generated QA?
59. What sample size is enough for QA sampling before launch?
60. Do you want an evaluation harness with known questions and expected sources?

## G. Deployment & operations
61. Where will this pipeline run? (Your laptop, a VM, GitHub Actions, cloud?)
62. How often should we re-scrape sources?
63. Who receives alerts if a spider breaks?
64. What is the storage budget for raw data?
65. Do you need automatic Qdrant sync, or manual trigger?
66. Should the pipeline be containerized with Docker?
67. Do you need a cron schedule for nightly re-runs?
68. What is the fallback if a source is temporarily down during a scheduled run?
69. Should logs be sent to a central logging service?
70. Do you need backups of the raw cache and vector DB?

## H. Methodology alignment
71. Which of the 20 sources map to Tier A, B, or C in the methodology note?
72. Are there additional Tier C sources (Qur’an, hadith collections) we should
    ingest?
73. Should every chunk include a `counter_objection` field, or is that generated
    at query time?
74. Should we pre-compute `hidden_premises` for each shubha, or only on demand?
75. What is the canonical question list you already have, if any?
76. Should we store the “strongest skeptical formulation” of each objection as a
    separate field?
77. Should we tag records by objection type (logical, historical, moral,
    scientific, textual, emotional)?
78. How do we link related questions across languages? (canonical ID?)
79. Should we keep a separate “evidence matrix” per shubha, or is that built at
    query time?
80. Do you want the ingestion pipeline to feed the “publish gate” checklist
    automatically?
