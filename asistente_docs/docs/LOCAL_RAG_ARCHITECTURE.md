# 🚀 Local-First RAG Architecture (2026 Best Practices)

## Overview

This document explains how the application implements a **100% local, privacy-first RAG system** using the 2026 standard stack:

- **Ollama** - Local LLM inference (Llama 3, DeepSeek-R1, Gemma, etc.)
- **FAISS** - Local vector database
- **Sentence-Transformers** - Local embeddings (no internet needed)
- **LangChain** - RAG orchestration framework

## 🏗️ Architecture Components

### 1. The Local Tech Stack

```
┌─────────────────────────────────────────────────────────┐
│                   React Frontend                        │
│              (Upload PDFs + Chat UI)                    │
└──────────────────┬──────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────┐
│                 FastAPI Backend                         │
│                                                          │
│  ┌────────────────────────────────────────────────┐    │
│  │  Ingestion Pipeline (Upload → Vectorize)       │    │
│  │  1. PyPDF Parser                               │    │
│  │  2. RecursiveCharacterTextSplitter             │    │
│  │  3. HuggingFaceEmbeddings (all-MiniLM-L6-v2)  │    │
│  │  4. FAISS.save_local()                         │    │
│  └────────────────────────────────────────────────┘    │
│                                                          │
│  ┌────────────────────────────────────────────────┐    │
│  │  Retrieval Pipeline (Query → Answer)           │    │
│  │  1. FAISS.load_local()                         │    │
│  │  2. Similarity Search (Top-K)                  │    │
│  │  3. RetrievalQA Chain                          │    │
│  │  4. Ollama LLM (local inference)               │    │
│  └────────────────────────────────────────────────┘    │
└─────────────────┬───────────────────┬───────────────────┘
                  │                   │
                  ▼                   ▼
        ┌─────────────────┐  ┌─────────────────┐
        │  FAISS Index    │  │  Ollama Server  │
        │  (Disk Storage) │  │  (localhost)    │
        └─────────────────┘  └─────────────────┘
```

### 2. Ingestion Pipeline (The "Reader")

**Trigger**: User uploads PDF files from React UI

**Backend Flow**:

```python
from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS

# 1. LOAD PDF
loader = PyPDFLoader("document.pdf")
pages = loader.load()

# 2. RECURSIVE CHUNKING
# Splits on \n\n → \n → spaces (avoids cutting words)
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=100
)
docs = text_splitter.split_documents(pages)

# 3. LOCAL EMBEDDINGS (all-MiniLM-L6-v2)
embeddings = HuggingFaceEmbeddings(
    model_name="all-MiniLM-L6-v2",
    model_kwargs={'device': 'cpu'},
    encode_kwargs={'normalize_embeddings': True}
)

# 4. SAVE TO FAISS (persistent on disk)
vector_db = FAISS.from_documents(docs, embeddings)
vector_db.save_local("data/vector_dbs/{doc_id}")
```

**File**: [src/core/vector_store.py](../src/core/vector_store.py)

**Key Features**:
- ✅ Metadata preservation (filename, page_number)
- ✅ Disk persistence (survives restarts)
- ✅ No internet required after first model download
- ✅ 100% private (data never leaves your machine)

### 3. Retrieval Pipeline (The "Thinker")

**Trigger**: User sends chat message from React

**Backend Flow**:

```python
from langchain_community.vectorstores import FAISS
from langchain_community.llms import Ollama
from langchain.chains import RetrievalQA

# 1. LOAD FAISS INDEX
embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
vector_db = FAISS.load_local(
    "data/vector_dbs/{doc_id}",
    embeddings,
    allow_dangerous_deserialization=True
)

# 2. CONNECT TO LOCAL OLLAMA
llm = Ollama(
    model="llama3",
    base_url="http://localhost:11434"
)

# 3. CREATE RETRIEVAL CHAIN
qa_chain = RetrievalQA.from_chain_type(
    llm=llm,
    chain_type="stuff",
    retriever=vector_db.as_retriever(search_kwargs={"k": 3}),
    return_source_documents=True
)

# 4. GET ANSWER
result = qa_chain.invoke({"query": "What is the warranty period?"})
answer = result["result"]
sources = result["source_documents"]
```

**File**: [src/api/routes.py](../src/api/routes.py) (line 461+)

**Key Features**:
- ✅ Top-K retrieval (default K=3)
- ✅ Source document tracking
- ✅ Streaming response support
- ✅ Fallback mode (works without LLM)

### 4. Session & Persistence

**Directory Structure**:
```
data/
├── uploads/                    # Original PDF files
├── vector_dbs/
│   ├── {doc_id_1}/
│   │   └── index.faiss        # Persistent FAISS index
│   ├── {doc_id_2}/
│   │   └── index.faiss
│   └── chats/
│       └── {chat_id}/
│           └── index.faiss    # Chat-specific merged index
└── cache/
    └── metadata.pkl           # Document metadata
```

**Persistence Strategy**:
1. Each document gets a unique `doc_id` (MD5 hash)
2. FAISS index saved with `vector_db.save_local()`
3. Index loaded with `FAISS.load_local()` on subsequent queries
4. No re-processing needed (instant startup)

**File**: [src/core/vector_store.py](../src/core/vector_store.py)

## 🔧 Configuration

### Environment Variables (.env)

```bash
# LLM Settings
LLM_ENABLED=1                              # Set to 0 to disable LLM
LOCAL_API_URL=http://localhost:11434       # Ollama server URL
DEFAULT_MODEL=llama3                       # Ollama model to use

# Timeouts
LLM_CONNECT_TIMEOUT=2.0                    # Connection timeout
LLM_TIMEOUT=60.0                           # Request timeout

# Embeddings
EMBEDDING_MODEL=all-MiniLM-L6-v2          # HuggingFace model

# Text Splitting
CHUNK_SIZE=1000                            # Characters per chunk
CHUNK_OVERLAP=100                          # Overlap between chunks
```

### Supported Ollama Models

- `llama3` - Best general-purpose (recommended)
- `gemma3:12b` - Google's Gemma
- `deepseek-r1` - DeepSeek reasoning model
- `mistral` - Mistral AI model
- `phi` - Microsoft's Phi model

Download with: `ollama pull <model_name>`

## 🚀 Quick Start

### 1. Install Ollama

```bash
# macOS
brew install ollama

# Linux
curl https://ollama.ai/install.sh | sh

# Windows
# Download from https://ollama.ai
```

### 2. Pull a Model

```bash
ollama pull llama3
```

### 3. Start Ollama Server

```bash
ollama serve
```

### 4. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 5. Run the Application

```bash
# Backend
python main.py

# Frontend (separate terminal)
cd frontend-react
npm install
npm run dev
```

## 📝 API Endpoints

### Upload PDF
```http
POST /upload
Content-Type: multipart/form-data

files: <PDF files>
```

### Query Documents
```http
POST /query
Content-Type: application/json

{
  "question": "What is the warranty period?",
  "doc_ids": ["abc123"],  // Optional
  "use_global_faiss": false
}
```

### Create Chat
```http
POST /chats
Content-Type: application/json

{
  "title": "My Research Chat"
}
```

### Reset Session
```http
POST /reset
```

## 💡 Example: Standalone Script

See [scripts/demo_local_rag.py](../scripts/demo_local_rag.py) for a complete standalone example:

```bash
python scripts/demo_local_rag.py manual.pdf "What is the warranty period?"
```

This demonstrates the exact pattern from your requirements:
1. Load PDF with PyPDFLoader
2. Chunk with RecursiveCharacterTextSplitter
3. Embed with HuggingFaceEmbeddings
4. Save/Load FAISS index
5. Query with Ollama via RetrievalQA

## 🔒 Privacy Guarantees

✅ **No External APIs**
- No OpenAI, Anthropic, or cloud services
- All processing happens on your machine

✅ **Offline Capable**
- Works without internet (after initial model download)
- FAISS indices persist on disk

✅ **Data Never Leaves**
- PDFs stored locally in `data/uploads/`
- Vectors stored locally in `data/vector_dbs/`
- LLM inference runs on your hardware

✅ **No Telemetry**
- No usage tracking
- No data collection
- No external connections

## 🎯 Why This Architecture?

### Compared to Custom Implementation

**Before** (Custom HTTP handling):
```python
class LocalAPILLM(LLM):
    def _call(self, prompt, ...):
        response = httpx.post(self.api_url, json=payload)
        # Custom error handling, streaming logic, etc.
```

**After** (LangChain native):
```python
llm = Ollama(model="llama3", base_url="http://localhost:11434")
# Automatic error handling, streaming, retries
```

**Benefits**:
- 🔧 **Less Code**: 150 lines → 50 lines
- 🐛 **Fewer Bugs**: Tested by thousands of users
- 📚 **Better Docs**: Official LangChain documentation
- 🚀 **More Features**: Built-in streaming, callbacks, async
- 🔄 **Easier Maintenance**: Updates handled by LangChain team

### Compared to Cloud APIs

| Feature | Local-First | Cloud API |
|---------|-------------|-----------|
| Privacy | ✅ Complete | ❌ Data sent externally |
| Cost | ✅ $0/month | ❌ $20-100/month |
| Speed | ✅ LAN latency | ❌ Internet latency |
| Offline | ✅ Works | ❌ Requires internet |
| Scalability | ⚠️ Hardware limited | ✅ Auto-scales |

## 🧪 Testing

Run the validation script:

```bash
python validate_implementation.py
```

This checks:
- ✅ All dependencies installed
- ✅ Ollama server reachable
- ✅ Models available
- ✅ FAISS persistence working
- ✅ Embeddings generating correctly

## 📚 Further Reading

- [LangChain Documentation](https://python.langchain.com/docs/get_started/introduction)
- [Ollama Documentation](https://github.com/ollama/ollama)
- [FAISS Documentation](https://github.com/facebookresearch/faiss)
- [Sentence-Transformers](https://www.sbert.net/)

## 🤝 Contributing

To extend the system:

1. **Add new embedding models**: Modify `EMBEDDING_MODEL` in config
2. **Add new LLM models**: `ollama pull <model>` and update `DEFAULT_MODEL`
3. **Adjust chunk size**: Tune `CHUNK_SIZE` and `CHUNK_OVERLAP`
4. **Customize prompts**: Modify RetrievalQA chain parameters

## 📄 License

This architecture follows open-source best practices and is designed for educational and production use.
