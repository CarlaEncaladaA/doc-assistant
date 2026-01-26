# Connect Local Folder of PDFs - Feature Implementation Guide

## Overview

This feature enables the chatbot to ingest and index multiple PDFs from a local folder, creating a unified RAG (Retrieval-Augmented Generation) knowledge base per chat session. All PDFs are processed locally without sending raw text to the LLM.

## Key Features

✅ **Secure Path Resolution**: All folder access is restricted to `PDF_ROOT_DIR` with validation against path traversal attacks.

✅ **Hash-Based Deduplication**: Files are identified by SHA256 hash; duplicate files are reused without re-indexing.

✅ **Per-Chat Document Association**: Documents are scoped to chats; queries only use documents explicitly associated with that chat.

✅ **Graceful Error Handling**: Corrupted or password-protected PDFs are skipped with detailed error messages; the process continues for other files.

✅ **Document Traceability**: Each indexed document includes metadata (filename, path, collection, chunks, etc.) for source citations.

✅ **Batch Processing**: Large folders are processed efficiently with configurable limits.

---

## Configuration

### Environment Variables

Add to your `.env` file:

```env
# Root directory for local PDF ingestion
# All relative paths in connect-folder requests must be inside this directory
PDF_ROOT_DIR=/path/to/pdf/library
# or relative to project root:
PDF_ROOT_DIR=data/pdf_library
```

If `PDF_ROOT_DIR` is not set, it defaults to `data/pdf_library/` relative to the project root.

### Settings

Configuration limits in `src/core/config.py`:

```python
MAX_PDFS_PER_FOLDER: int = 80       # Max PDFs per folder ingestion
FOLDER_TOP_DOCS: int = 10            # Max document candidates per query
FOLDER_TOP_CHUNKS: int = 20          # Max chunks passed to LLM
```

---

## API Endpoint

### POST `/documents/connect-folder`

Connects a folder of PDFs to a chat session.

**Request Body** (Pydantic schema):

```json
{
  "chat_id": "string",              // Required: Target chat UUID
  "relative_folder": "string",      // Required: Relative path within PDF_ROOT_DIR
  "collection": "string or null",   // Optional: Tag for grouping (defaults to folder name)
  "recursive": boolean,             // Optional: Search recursively for PDFs (default: true)
  "reindex": boolean                // Optional: Force reindex even if hash matches (default: false)
}
```

**Response Body** (Pydantic schema):

```json
{
  "chat_id": "string",
  "collection": "string",
  "added": 0,                       // Count of newly indexed documents
  "skipped": 0,                     // Count of duplicates (already indexed)
  "associated_existing": 0,         // Count of existing docs associated to chat
  "errors": [
    {
      "file": "filename.pdf",
      "error": "Error message"
    }
  ],
  "documents": [
    {
      "doc_id": "uuid",
      "filename": "paper.pdf",
      "collection": "Research Papers",
      "status": "added | associated | error",
      "chunks_count": 42
    }
  ]
}
```

**Status Codes**:
- `200 OK`: Folder connected successfully (may include per-file errors)
- `400 Bad Request`: Invalid path, folder not found, validation error
- `404 Not Found`: Chat not found
- `500 Internal Server Error`: Server-side error

---

## Usage Examples

### Example 1: Connect a folder of academic papers

```bash
curl -X POST http://localhost:8000/documents/connect-folder \
  -H "Content-Type: application/json" \
  -d '{
    "chat_id": "550e8400-e29b-41d4-a716-446655440000",
    "relative_folder": "academic/computer_science",
    "collection": "CS Papers 2023",
    "recursive": true,
    "reindex": false
  }'
```

**Expected Response**:
```json
{
  "chat_id": "550e8400-e29b-41d4-a716-446655440000",
  "collection": "CS Papers 2023",
  "added": 5,
  "skipped": 2,
  "associated_existing": 1,
  "errors": [
    {
      "file": "corrupted.pdf",
      "error": "Unable to parse PDF: corrupted file"
    }
  ],
  "documents": [
    {
      "doc_id": "60a5f2c0-8e7e-4b3f-9c2a-1e5f8c7b9d3a",
      "filename": "paper_1.pdf",
      "collection": "CS Papers 2023",
      "status": "added",
      "chunks_count": 48
    },
    {
      "doc_id": "5e8c1a2b-3d4e-4f5a-6b7c-8d9e0f1a2b3c",
      "filename": "paper_2.pdf",
      "collection": "CS Papers 2023",
      "status": "associated",
      "chunks_count": 0
    }
  ]
}
```

### Example 2: Non-recursive folder connection

```bash
curl -X POST http://localhost:8000/documents/connect-folder \
  -H "Content-Type: application/json" \
  -d '{
    "chat_id": "550e8400-e29b-41d4-a716-446655440000",
    "relative_folder": "reports",
    "collection": null,
    "recursive": false,
    "reindex": false
  }'
```

### Example 3: Force reindex of existing documents

```bash
curl -X POST http://localhost:8000/documents/connect-folder \
  -H "Content-Type: application/json" \
  -d '{
    "chat_id": "550e8400-e29b-41d4-a716-446655440000",
    "relative_folder": "updated_research",
    "collection": "Updated Papers",
    "recursive": true,
    "reindex": true
  }'
```

---

## Folder Structure Example

```
data/pdf_library/                    <- PDF_ROOT_DIR
├── academic/
│   ├── computer_science/
│   │   ├── paper_1.pdf
│   │   ├── paper_2.pdf
│   │   └── subdir/
│   │       └── paper_3.pdf
│   └── physics/
│       ├── quantum.pdf
│       └── relativity.pdf
├── research/
│   ├── papers/
│   │   ├── study_1.pdf
│   │   └── study_2.pdf
│   └── reports/
│       └── annual_report.pdf
└── technical/
    ├── guide_1.pdf
    ├── guide_2.pdf
    └── corrupted.pdf  (will be skipped with error)
```

**Connect Examples**:
- `relative_folder: "academic/computer_science"` → finds paper_1.pdf, paper_2.pdf, paper_3.pdf (recursive)
- `relative_folder: "research/papers"` (recursive=false) → finds study_1.pdf, study_2.pdf only
- `relative_folder: "technical"` → finds guide_1.pdf, guide_2.pdf, logs error for corrupted.pdf

---

## Security Considerations

### Path Traversal Prevention

The `FolderPathResolver` validates all paths:

```python
# SAFE: Resolves to data/pdf_library/research/papers
relative_folder: "research/papers"

# DENIED: Path escapes PDF_ROOT_DIR
relative_folder: "../../../etc/passwd"

# DENIED: Absolute path
relative_folder: "/etc/passwd"
```

### Recommended Setup

1. **Create a dedicated folder** for PDF ingestion:
   ```bash
   mkdir -p data/pdf_library
   ```

2. **Set environment variable**:
   ```bash
   export PDF_ROOT_DIR=/absolute/path/to/data/pdf_library
   ```

3. **Restrict filesystem permissions**:
   ```bash
   chmod 750 data/pdf_library
   ```

---

## Implementation Details

### Service Layer Architecture

**File**: `src/core/folder_connector.py`

```python
class FolderPathResolver
├── resolve_safe_folder(root_dir, relative_folder)  # Path validation
└── validate_folder_exists(folder_path)             # Directory check

class DocumentHashRegistry
├── compute_file_hash(file_path)      # SHA256 hash computation
├── register_document(...)             # Persist document metadata
├── get_document_by_hash(file_hash)    # Deduplication lookup
└── hash_exists(file_hash)             # Hash existence check

class PDFFileLister
└── iter_pdfs(folder, recursive)      # PDF discovery

class FolderConnector (Main Service)
├── connect_folder_to_chat(...)        # Orchestration entrypoint
└── _process_single_pdf(...)           # Per-file ingestion
```

### API Route

**File**: `src/api/routes.py`

```python
@router.post("/documents/connect-folder", response_model=ConnectFolderResponse)
async def connect_folder(request: ConnectFolderRequest):
    # Validate chat exists
    # Call folder_connector.connect_folder_to_chat()
    # Return response with per-file status
```

### Document Registry

**File**: `data/documents_registry.json`

Persistent registry of indexed documents:

```json
{
  "sha256_hash_abc123": {
    "doc_id": "60a5f2c0-8e7e-4b3f-9c2a-1e5f8c7b9d3a",
    "filename": "paper.pdf",
    "file_path": "/path/to/pdf_library/academic/paper.pdf",
    "collection": "CS Papers 2023",
    "pages": 42,
    "chunks_count": 48,
    "created_at": "2024-01-15T10:30:00.000000",
    "updated_at": "2024-01-15T10:30:00.000000"
  }
}
```

---

## Query Integration (Existing)

Once documents are connected to a chat, queries automatically use them:

```bash
curl -X POST http://localhost:8000/chats/550e8400-e29b-41d4-a716-446655440000/query \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What are the main findings in these papers?"
  }'
```

The query endpoint:
1. Gets document IDs associated with the chat (from MongoDB/JSON)
2. Retrieves top-k chunks from each document's FAISS index
3. Passes only top chunks to the LLM (RAG)
4. Returns answer with source citations

---

## Error Handling

### Per-File Error Scenarios

| Scenario | Status | Recovery |
|----------|--------|----------|
| File cannot be read | `error` | Skip file, continue batch |
| PDF is corrupted | `error` | Skip file, continue batch |
| PDF is password-protected | `error` | Skip file, continue batch |
| Insufficient memory | `error` | Skip file, continue batch |
| File hash already indexed | `associated` | Reuse without re-processing |
| Successful indexing | `added` | Document ready for queries |

### Response Handling

- **Success with errors**: HTTP 200, `documents[]` includes successes, `errors[]` lists failures
- **Complete failure**: HTTP 400, no documents added/associated
- **Validation error**: HTTP 400, invalid path or chat not found

---

## Performance Tuning

### For Large Folders

1. **Batch size**: Adjust `MAX_PDFS_PER_FOLDER` in config (default: 80)
2. **Chunk settings**: Modify in `config.py`:
   ```python
   CHUNK_SIZE: int = 1200          # Larger = fewer chunks
   CHUNK_OVERLAP: int = 200        # Smaller = less redundancy
   ```
3. **Embedding model**: Use a faster model in settings:
   ```python
   EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
   ```

### For Queries

- `FOLDER_TOP_DOCS`: Limit number of documents searched (default: 10)
- `FOLDER_TOP_CHUNKS`: Limit chunks passed to LLM (default: 20)

---

## Testing Checklist

- [ ] Create test folder structure in `data/pdf_library/`
- [ ] Copy 3-5 PDF files into `data/pdf_library/test/`
- [ ] Run backend: `python -m uvicorn src.api.app:app --reload`
- [ ] Create a chat via `POST /chats`
- [ ] Call `POST /documents/connect-folder` with `relative_folder: "test"`
- [ ] Verify response includes documents with status "added"
- [ ] Query the chat with `POST /chats/{chat_id}/query`
- [ ] Verify answer uses documents from the folder
- [ ] Call connect-folder again with same folder → should get status "associated"
- [ ] Test with invalid path → should get HTTP 400
- [ ] Test with non-existent chat → should get HTTP 404

---

## Files Modified/Added

### New Files
- `src/core/folder_connector.py` - Main service logic
- `test_connect_folder.sh` - Bash test script
- `FOLDER_CONNECTOR_GUIDE.md` - This documentation

### Modified Files
- `src/core/config.py` - Added `PDF_ROOT_DIR`, `DOCUMENTS_REGISTRY_PATH`
- `src/models/schemas.py` - Added request/response schemas
- `src/api/routes.py` - Added `POST /documents/connect-folder` endpoint

---

## Next Steps / Future Enhancements

1. **Async Folder Ingestion**: Use Celery/FastAPI background tasks for large folders
2. **Folder Monitoring**: Watch `PDF_ROOT_DIR` for new PDFs and auto-ingest
3. **Per-Document Retrieval Stats**: Track which documents are most useful
4. **Folder Deletion**: Endpoint to disconnect and remove folder documents
5. **Batch Re-indexing**: Re-index all documents by folder
6. **Full-Text Search**: Add search endpoint to find PDFs before querying

---

## Support & Debugging

### Common Issues

**Issue**: "Path escapes root directory"
```
Solution: Ensure relative_folder only contains subdirs of PDF_ROOT_DIR
Example: Use "research/papers" not "../../sensitive"
```

**Issue**: "Folder does not exist"
```
Solution: Create folder and add PDFs:
  mkdir -p data/pdf_library/academic
  cp my_papers/*.pdf data/pdf_library/academic/
```

**Issue**: "No PDF files found"
```
Solution: Verify PDFs are in the correct folder and have .pdf extension
  ls data/pdf_library/academic/  # should show *.pdf files
```

**Issue**: Permission denied when reading PDFs
```
Solution: Check filesystem permissions:
  chmod 755 data/pdf_library
  chmod 644 data/pdf_library/**/*.pdf
```

---

## References

- **FAISS Indexing**: `src/core/vector_store.py`
- **Chat Management**: `src/core/chat_manager.py`
- **Document Processing**: `src/core/document_processor.py`
- **LLM Integration**: `src/models/llm.py`
