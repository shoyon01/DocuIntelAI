# Final Windows evaluation

Measured on 27 December 2026 using the candidate's Windows system. Source: the supplied raw benchmark JSON files and automated test log. Earlier Linux evidence remains separate.

## Test design and results

Both runs used 10 labeled synthetic files, of which nine were valid, plus one deliberately corrupted PDF. The nine valid files contain 12 expected invoice records, eight scalar fields per record. Invoices are matched by ID, with normalized scalar values and exact normalized line-item sets. An expected null is counted as correct only when it remains missing. The benchmark counts both Completed and Needs review as technical processing success, not financial approval. Worker times include the failed input and exclude the separate stress run.

| Metric | Rules only | AI-enabled |
|---|---:|---:|
| Python version | 3.15.3 | 3.15.3 |
| Workers | 2 | 1 |
| Model | Disabled | qwen2.5:3b |
| Embedding model | Disabled | nomic-embed-text |
| Scalar fields correct | 96/96 (100%) | 96/96 (100%) |
| Present fields correct | 95/95 | 95/95 |
| Expected missing fields preserved | 1/1 | 1/1 |
| Exact line-item sets | 12/12 | 12/12 |
| Unexpected invoice IDs | 0 | 0 |
| Completed / review / failed | 7 / 2 / 1 | 7 / 2 / 1 |
| Technical processing success / failure | 90% / 10% | 90% / 10% |
| Mean worker seconds per file | 0.442 | 28.145 |

### Per-file results

| Input | Status (both) | Scalar fields correct (both) | Rules seconds | AI seconds |
|---|---|---:|---:|---:|
| invoice_reference.pdf | completed | 8/8 | 0.441 | 28.746 |
| two_invoices.pdf | completed | 16/16 | 0.614 | 49.182 |
| invoice_photo.jpg | completed | 8/8 | 0.883 | 24.124 |
| degraded_scan.png | completed | 8/8 | 0.753 | 23.949 |
| scanned_invoice.pdf | completed | 8/8 | 0.591 | 25.475 |
| multi_frame.tiff | completed | 16/16 | 0.887 | 50.096 |
| invoice_register.xlsx | review | 16/16 | 0.104 | 39.678 |
| needs_review.csv | review | 8/8 | 0.073 | 18.694 |
| legacy_register.xls | completed | 8/8 | 0.048 | 21.465 |
| corrupted.pdf | failed | N/A | 0.024 | 0.039 |

## 1,000-page generated digital PDF stress test

- Input: 679,756 bytes; 1,000 pages.
- Result: 1,000 source units and 1,000 invoice records; Completed; no error.
- Worker time: 19.5761 seconds; wall time: 22.304 seconds.
- Worker throughput: 51.08 pages/second.
- Rules-only configuration; the AI run omitted this stress test.
- The benchmark checks counts and throughput, not the accuracy of every field on the 1,000 pages. It is not a 1,000-page OCR or production load test.

## Observed Windows workflow

- Digital PDF, scanned PDF, JPG, PNG, TIFF and spreadsheet fixtures were processed and inspected. The workbook contains INV-1001 and INV-1009; a legacy XLS and a CSV were processed.
- Reference invoice: actual rules+ollama method and zero validation issues after the model-agreement correction.
- Keyword search for “office supplies” returned no documents; Semantic mode returned the indexed reference PDF. This is one qualitative test, not a retrieval-quality benchmark.
- Positive PDF-to-XLSX comparison: INV-1001 vs INV-1001, all nine checks matched. Negative: INV-1001 vs INV-1009, six matches and three mismatches (invoice number, supplier and line-item content).
- CSV: missing customer and inconsistent total were correctly flagged. Correcting the synthetic total from 108 to 105 resolved the arithmetic issue and kept the unknown customer missing. History and the changed-only scalar provenance fix were checked.
- Corrupted PDF: failed gracefully with a FileDataError.
- Automated suite: 17 tests passed in 3.017 seconds on Windows. Real OCR was tested; unit tests for the model and embeddings use mocks. The separate local model run and UI test supplement these automated tests.

## Limitations and interpretation

100% is the observed accuracy on these 12 synthetic labeled invoices, not a real-world estimate or standalone LLM score. The same score in both modes demonstrates no accuracy gain on these fixtures. The hybrid configuration's mean was approximately 63.7 times the baseline mean; the model, embedding and worker settings differ, so the comparison cannot isolate LLM latency. Actual model use is evidenced by the rules+ollama UI result; the benchmark's configured mode does not prove successful inference for every individual record. No independent semantic ranking metric, multilingual test, memory measurement, 1,000-page AI/OCR stress test, or multi-user production load test was performed. Missing evidence must not be invented. Deprecation warnings appeared in the test log but did not prevent the suite from passing.

## Evidence files and reproduction

- [PDF evaluation report](DocuIntelAI_Final_Evaluation_Report.pdf)
- `evaluation-windows.json`: unmodified candidate-supplied Windows baseline and stress results.
- `evaluation-ai-windows.json`: unmodified candidate-supplied AI-enabled benchmark.
- `test-windows-results.txt`: unmodified PowerShell test output (UTF-16).
- Earlier Linux logs remain in the repository under `evaluation.json`, `test-results.txt`, `benchmark-console.txt` and `ui-test-results.txt`.

Use the README commands from the repository root to reproduce tests and benchmark runs. Preserve these historical logs separately from rerun outputs.
