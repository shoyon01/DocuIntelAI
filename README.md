# DocuIntel AI

Local-first AI-powered document intelligence, invoice validation and cross-verification. An implementation of the supplied AI Engineer assignment. **Python + React + FastAPI + SQLite FTS5 + local Ollama (optional at runtime)**. No paid API key, Docker, PostgreSQL or GPU is required for the baseline.

## 1. Windows quick start

1. Extract the ZIP into a regular folder (e.g., `C:\Projects\DocuIntelAI`). Open that folder in VS Code. Use the bundled `frontend/dist` build: **Node.js is not required just to run the included application**.
2. In VS Code's terminal, run `python --version`. If necessary, install Python 3.12 (64-bit) from https://www.python.org/downloads/windows/ and enable the PATH option during installation. Python 3.11 or 3.12 is recommended; the actual Windows benchmark logs report Python 3.15.3. Compatibility with other Python versions depends on available dependency wheels.
3. Double-click `setup_windows.bat`, or run `.\setup_windows.bat` in the terminal. It creates a virtual environment and installs requirements; internet access is required for the first setup.
4. Double-click `start_windows.bat`. In your browser open http://127.0.0.1:8000. The API docs are http://127.0.0.1:8000/docs. Keep the terminal open; press Ctrl+C to stop.
5. Upload `samples/invoice_reference.pdf` and `samples/invoice_register.xlsx`. Select **Inspect** to view extracted JSON, field evidence, source text, financial issues and correction history. Both files contain the same invoice `INV-1001`; duplicate warnings are expected. Use **Cross-verification** to compare them. The UI updates from the real API, not sample hard-coded counts.

### Enable OCR (required for scan/image tests)

Install Tesseract OCR for Windows using the installation guidance at https://tesseract-ocr.github.io/tessdoc/Installation.html. After installation, reopen your terminal and check:

```powershell
tesseract --version
```

If the command is not on PATH, the bundled start/test scripts automatically detect `C:\Program Files\Tesseract-OCR\tesseract.exe`. Otherwise set it for the current PowerShell session:

```powershell
$env:TESSERACT_CMD = 'C:\Your\Actual\Path\tesseract.exe'
.\start_windows.bat
```

Select English language data during installation. Upload `invoice_photo.jpg`, `degraded_scan.png`, `scanned_invoice.pdf`, and `multi_frame.tiff` to verify OCR.

### Free local AI + semantic search (required to demonstrate AI)

1. Download Ollama for Windows from https://ollama.com/download/windows, install and start the desktop application. Restart VS Code so its terminal picks up the command.
2. Run the following one at a time (internet required for initial model downloads; small model and embeddings chosen for 16 GB RAM):

```powershell
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
ollama list
```

3. Stop the old server with Ctrl+C, then run `.\start_with_ai_windows.bat`. AI processing may be slower on CPU; there is no guarantee of specific latency on your hardware. The script selects a single worker to reduce simultaneous model load. Models are not bundled. Model references: https://ollama.com/library/qwen2.5:3b and https://ollama.com/library/nomic-embed-text.
4. Check `/api/health`. `ai_model` and `embedding_model` show the configured names; they are configuration indicators, not proof of connectivity. Upload fresh files, inspect `method`/field evidence, and if local AI is unavailable the record will contain an explicit fallback warning. Use **Semantic** search with a related query; old rules-only documents must be reprocessed to create embeddings. If you reprocess a document, its current corrections are replaced (history remains). Verify AI and embeddings with actual outputs before recording.

`qwen2.5:3b` is a compact local LLM; exact quote verification provides an additional guard against hallucination, though it cannot prove that an extracted value represents the correct field. AI is optional at runtime, not optional in the assignment demonstration. The real local models were exercised on Windows; evaluation results are reported separately from the rules-only baseline below.

## 2. CLI launch (cross-platform)

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1 (or use bundled .bat scripts)
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

If editing React: install a supported Node.js LTS release from https://nodejs.org/; then run `cd frontend; npm ci; npm run build`. Restart Python server after building. For frontend development run `npm run dev` in a second terminal, then open the Vite URL; requests proxy to FastAPI on port 8000.

## 3. Architecture and source layout

```
DocuIntelAI/
├── app/                FastAPI, parsing, extraction, validation, persistence, jobs, search
├── frontend/           React source, npm lockfile, prebuilt dist
├── samples/            Synthetic labeled invoice files and expected JSON
├── scripts/            Sample generator and executable benchmark
├── tests/              Automated test suite
├── docs/               Architecture, schema, evaluation, AI disclosure, walkthrough
├── setup_windows.bat
├── start_windows.bat
├── start_with_ai_windows.bat
├── test_windows.bat
├── benchmark_windows.bat
└── requirements.txt
```

See `docs/ARCHITECTURE.md` for flowchart and ER diagram. SQLite WAL is appropriate for a local, single-process assignment demo, whereas PostgreSQL, pgvector, worker queues and object storage are the recommended next step for production. The assignment explicitly permits alternative tools when design choices are explained.

## 4. REST API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Runtime configuration |
| POST | `/api/documents/upload` | Multipart `files`, batch upload (202 with per-file outcome) |
| GET | `/api/documents` | Paginated documents and counts, optional status |
| GET | `/api/documents/{id}` | Status, invoices, validation, history |
| GET | `/api/documents/{id}/text` | Paginated source text |
| GET | `/api/documents/{id}/download` | Download original |
| GET | `/api/search?q=...&mode=keyword` | FTS keyword search |
| GET | `/api/search?q=...&mode=semantic` | Embedding cosine search (models required) |
| PATCH | `/api/invoices/{id}` | Correct supplied fields, requires reason |
| POST | `/api/compare` | Compare invoice IDs from two documents |
| POST | `/api/documents/{id}/reprocess` | Retry or regenerate extraction |

Example structured result:

```json
{
  "invoice_number": "INV-1001",
  "invoice_date": "2026-12-20",
  "supplier_name": "Northstar Office",
  "customer_name": "Atlas Studio",
  "subtotal": "100.00",
  "tax": "5.00",
  "total": "105.00",
  "currency": "USD",
  "line_items": [{"description":"Office paper","quantity":"2","unit_price":"50.00","amount":"100.00"}]
}
```

The actual response also contains evidence, source labels, warnings and extraction method. Missing fields are `null`; decimal strings avoid binary rounding. Validation uses a fixed 0.02 tolerance, detects missing/invalid/negative amounts, line items vs subtotal, quantity × price, subtotal + tax vs total, and duplicate invoice numbers with matching suppliers.

## 5. Tests and evaluation

```powershell
.\test_windows.bat
.\benchmark_windows.bat
```

Or run `python -m unittest discover -v` and `python scripts/benchmark.py --output docs/evaluation-local.json`. Models are disabled in the bundled baseline scripts for reproducibility; for a separate genuine model benchmark start Ollama, set `AI_MODEL` and `EMBED_MODEL` environment variables, and try a smaller `--large-pages 0` evaluation after verifying the models. Do not overwrite the original measurement report. On CPU the model benchmark may take significantly longer.

The initial browser smoke test also passed in actual Chromium (see `docs/ui-test-results.txt` and dashboard screenshots). The optional `scripts/ui_smoke.py` can reproduce this with Playwright and a compatible Chromium binary.

### Actual Windows results

| Measurement | Rules only | AI-enabled |
|---|---:|---:|
| Scalar field exact match | 96/96 (100%) | 96/96 (100%) |
| Exact line-item sets | 12/12 | 12/12 |
| Completed / needs review / failed | 7 / 2 / 1 | 7 / 2 / 1 |
| Technical processing success (including review) | 90% | 90% |
| Mean worker time per file | 0.442 s | 28.145 s |
| 1,000-page digital PDF | 19.5761 s worker / 22.304 s wall | Not tested |

All 17 automated tests passed in 3.017 s on Windows. The models were qwen2.5:3b and nomic-embed-text through Ollama. The AI-enabled benchmark used one worker vs two for the baseline. The small, synthetic dataset contains 10 files (including one intentional corruption) and 12 invoices. These measurements do not establish real-world accuracy or standalone model quality.

See [the final evaluation report](docs/DocuIntelAI_Final_Evaluation_Report.pdf), [evaluation methodology](docs/EVALUATION.md), and the original Windows output files `docs/evaluation-windows.json`, `docs/evaluation-ai-windows.json`, `docs/test-windows-results.txt`. The earlier Linux evidence is retained in `docs/evaluation.json`, `docs/test-results.txt` and `docs/benchmark-console.txt`.

For another small real-model evaluation, run in a PowerShell terminal with Ollama running:

```powershell
$env:AI_MODEL="qwen2.5:3b"
$env:EMBED_MODEL="nomic-embed-text"
$env:WORKERS="1"
$env:TESSERACT_CMD="C:\Program Files\Tesseract-OCR\tesseract.exe"
.\.venv\Scripts\python.exe scripts\benchmark.py --large-pages 0 --output docs\evaluation-ai-rerun.json
```

Adjust the Tesseract path if needed. Preserve the original evidence files. Results vary by hardware and model availability.

## 6. Final submission checklist

- [x] Source code and built React frontend
- [x] Setup instructions and API documentation
- [x] Architecture and database schema (Mermaid source)
- [x] All seven accepted document extensions, plus JPEG/TIF aliases
- [x] Automated tests and actual baseline evaluation
- [x] Runtime prompt and AI-assisted development disclosure
- [x] Verify actual Windows installation and browser workflow
- [x] Run real local LLM and embedding models on the synthetic fixtures and a semantic search smoke test
- [ ] Broader real-world, heterogeneous invoice evaluation (future work)
- [ ] Create Git repository and push source (e.g. GitHub). Do not commit `.venv`, `data`, or `node_modules`. Commit the built frontend explicitly with `git add -f frontend/dist` if you want evaluators to run without Node.
- [ ] Record a real demonstration using `docs/WALKTHROUGH.md`

## 7. Key limitations and production safety

This is a local MVP, not a secure multi-user financial service. Run on localhost only. No authentication, distributed job workers, virus detection, user isolation, or encrypted storage is implemented. Free models can mislabel evidence, OCR may be inaccurate, complex invoices with unlabeled or split layouts need model assistance, tax/discount/credit-note/currency-specific rules need expansion, and worksheet input is assumed to have a header row. Grouping works best when invoice numbers are recognizable; ambiguous continuations require review. Cross-verification is between selected invoice records, not a whole-document reconciliation engine. Search vectors are in-process linear scans, not ANN indexes. Windows execution and real model integration have been observed on the supplied synthetic fixtures; broader validation remains necessary. See `docs/ARCHITECTURE.md` for scaling and safety decisions.
