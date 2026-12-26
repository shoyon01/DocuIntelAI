# Recorded walkthrough (approximately 6 minutes)

Record your actual Windows screen and explain in your own words. Keep Ollama running and launch the tested project with `start_with_ai_windows.bat` before recording. Review the code so you can answer follow-up questions. Use the existing tested records to avoid waiting on every inference.

| Timing | Screen and explanation |
|---|---|
| 0:00–0:35 | Introduce DocuIntel AI: local-first document processing, financial validation and cross-verification. Show architecture and folder tree; mention React, FastAPI, SQLite, OCR and local Ollama. |
| 0:35–1:10 | Show dashboard configuration and uploaded documents. Explain digital parsing vs OCR, processing queue, statuses and actual progress. Show the XLSX invoice dropdown with INV-1001 and INV-1009. |
| 1:10–1:55 | Inspect reference PDF: rules+ollama, source-text evidence and structured JSON. Explain independent rule evidence, AI proposal checks, null fields and retention of grounded values. Show a scanned PDF or image. |
| 1:55–2:35 | Search using Keyword for INV-1001; then Semantic for office supplies. Explain local embedding similarity. Only report what you observe. |
| 2:35–3:25 | Open Cross-verification. Reference PDF INV-1001 vs XLSX INV-1001: nine matches. Compare with XLSX INV-1009: show the three mismatched checks. Also demonstrate PDF-to-PDF if verified. |
| 3:25–4:15 | Inspect needs_review.csv. Show the existing correction's History (108 to 105), the remaining missing customer and source evidence retained on unchanged fields. No need to erase the saved correction merely for recording. Do not invent missing data. |
| 4:15–4:40 | Inspect corrupted.pdf: Failed with a clear error; app still works. Show API docs at /docs. |
| 4:40–5:35 | Open the final evaluation report. State 17/17 tests, 96/96 fields on synthetic invoices, 12/12 exact line-item sets, 90% technically processed including review, deliberate corrupt input, and 1,000-page digital rules-only stress test in 19.5761 worker seconds. Explain 0.442 s vs 28.145 s mean worker time, different configurations, no observed accuracy gain on these fixtures. |
| 5:35–6:00 | Summarize limitations: synthetic fixtures, slower hybrid inference, local single-user scope, simple evidence checks, future security and production scaling. Disclose AI-assisted development and your own testing and fixes. |

## Before pressing Record

- Confirm the demo app still shows the hybrid extraction result and semantic search works.
- Verify a real PDF-to-PDF comparison with two distinct PDF records. It should identify mismatches when the extracted invoices differ; do not claim a match simply because both documents are PDFs.
- Keep your project directory, browser, evaluation PDF and code open.
- If a file needs reprocessing for embeddings, remember that reprocess replaces current extracted values (history remains). Do not reprocess the manually corrected CSV unnecessarily.
- Pause or edit out waiting time, but do not fabricate processing results. Check that text and your narration are readable and audible.
