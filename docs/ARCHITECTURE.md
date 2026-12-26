# Architecture and database design

## Runtime architecture

```mermaid
flowchart TD
  U[React dashboard] -->|REST / multipart| A[FastAPI]
  A --> F[Local upload directory]
  A --> D[(SQLite WAL)]
  A --> Q[Persistent queued status]
  Q --> W[Bounded worker pool]
  F --> W
  W --> P[PyMuPDF page reader]
  W --> O[Pillow + Tesseract OCR]
  W --> S[CSV / openpyxl / xlrd rows]
  P --> E[Rule extraction and source evidence]
  O --> E
  S --> E
  E --> L[Optional local Ollama JSON extraction]
  L --> G[Grounding checks and invoice grouping]
  E --> G
  G --> V[Decimal financial validation]
  V --> D
  G --> B[Optional Ollama embeddings]
  B --> D
  D --> K[FTS5 keyword search]
  D --> M[Cosine semantic search]
  K --> A
  M --> A
  A --> C[Manual correction and revalidation]
  C --> D
  A --> X[Cross-verification of 2 invoice records]
  X --> D
```

### Storage model

```mermaid
erDiagram
  DOCUMENTS ||--o{ UNITS : contains
  DOCUMENTS ||--o{ INVOICES : yields
  DOCUMENTS ||--o{ HISTORY : tracks
  DOCUMENTS {
    TEXT id PK
    TEXT filename
    TEXT path
    TEXT sha256
    INTEGER size
    TEXT status
    INTEGER progress
    TEXT error
    TEXT created_at
    TEXT updated_at
    REAL elapsed
    TEXT methods
  }
  UNITS {
    INTEGER id PK
    TEXT document_id FK
    TEXT source
    TEXT text
    TEXT method
  }
  INVOICES {
    INTEGER id PK
    TEXT document_id FK
    TEXT data
    TEXT validation
    TEXT embedding
    TEXT embedding_model
    TEXT invoice_key
  }
  HISTORY {
    INTEGER id PK
    TEXT document_id FK
    TEXT timestamp
    TEXT event
    TEXT detail
  }
  KEYWORD_FTS {
    TEXT document_id
    TEXT source
    TEXT text
  }
  DOCUMENTS ||--o{ KEYWORD_FTS : indexes
```

The executable schema is in `app/db.py`. `keyword` is an FTS5 virtual table and the document ID is application-maintained rather than a foreign key. The `data` JSON contains eight scalar invoice fields, line items, per-field evidence, provenance, warnings and extraction method. Amounts are decimal strings, not binary floating-point. An invoice record has no automatic approval; `completed` means all configured checks passed, while `review` means an issue requires attention.

## Lifecycle and scaling

- `queued → processing → completed/review/failed`. Upload returns HTTP 202, and the UI polls until a terminal status. A bounded thread pool keeps OCR outside the upload API handler. SQLite stores queue state; on a single-process restart, unfinished processing jobs return to `queued`.
- PDF pages are read/rasterized one at a time. Workbook XLSX rows use read-only mode; XLS uses xlrd, and CSV rows stream through Python's CSV reader. Text is persisted per unit, so viewing can be paginated. The grouping accumulator keeps invoice results until a document completes and can grow for very large documents; XLS metadata/in-memory parsing is not fully streaming.
- A reprocess replaces prior extracted results; correction audit events remain in history. A changed value is marked with manual provenance; unchanged scalar values retain their source evidence, and financial validation plus duplicate checks are rerun.
- Cross-verification compares two selected extracted invoice records across formats, not page visuals. Numeric comparisons use a 0.02 absolute tolerance and line-item multisets. Missing fields are never silently treated as matches.
- FTS5 supports exact/prefix lexical search. Semantic mode uses local embeddings of invoice field values plus line item descriptions, stored in SQLite; cosine similarity is computed over available vectors. Production needs an ANN index (e.g. pgvector), pagination of invoices and asynchronous vector indexing.
- A company-scale deployment should replace the in-process pool with durable Redis/Celery or a managed queue, move blobs to object storage, migrate to PostgreSQL + pgvector, add OAuth/RBAC, per-tenant isolation, monitoring, backpressure, job leases, retention policies, and secure TLS. Run one API process here because the local queue has no distributed locks.

## Security and reliability

Localhost binding only, generated file IDs, sanitized display names, extension checks, size limits, XLSX expanded size check, PDF page and image limits, OCR subprocess timeout and no shell, SQL parameter binding, HTML output escaped by React, original downloads forced as attachments, no third-party LLM transmission when using default localhost Ollama. Missing/invalid AI evidence rejected; prompt injection mitigated, not eliminated. No authentication, authorization, antivirus, production upload proxy, encrypted storage, compliance guarantees or malware sandbox. Never expose this demonstration server directly to the public internet or process untrusted confidential production files. Configure a reverse proxy for multipart body limits; application limits apply after FastAPI's multipart parser. OCR is English-focused and does not guarantee recovery of unreadable scans.
