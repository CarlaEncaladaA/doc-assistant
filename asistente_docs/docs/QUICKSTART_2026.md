# 🎯 Quick Start Guide - 2026 Local RAG Pattern

This guide shows you how to use the **exact 2026 pattern** for local-first RAG as requested.

## ✅ Prerequisites

1. **Ollama installed and running**
   ```bash
   # macOS
   brew install ollama
   
   # Linux
   curl https://ollama.ai/install.sh | sh
   
   # Start server
   ollama serve
   ```

2. **Pull a local model**
   ```bash
   ollama pull llama3
   ```

3. **Python dependencies**
   ```bash
   pip install -r requirements.txt
   ```

## 🚀 Method 1: Standalone Script (Pure 2026 Pattern)

Use the demo script that implements the **exact code pattern** you requested:

```bash
# Run with any PDF
python scripts/demo_local_rag.py path/to/document.pdf "Your question here"

# Example
python scripts/demo_local_rag.py manual.pdf "What is the warranty period?"
```

### What it does:

```python
# 1. LOAD & CHUNK
loader = PyPDFLoader("manual.pdf")
pages = loader.load()
text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
docs = text_splitter.split_documents(pages)

# 2. LOCAL EMBEDDINGS (No API key needed)
embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

# 3. SAVE TO FAISS
vector_db = FAISS.from_documents(docs, embeddings)
vector_db.save_local("local_faiss_index")

# 4. LOCAL QUERYING (Using Ollama)
llm = Ollama(model="llama3")
qa_chain = RetrievalQA.from_chain_type(
    llm=llm,
    chain_type="stuff",
    retriever=vector_db.as_retriever()
)

query = "What is the warranty period mentioned in the PDF?"
print(qa_chain.invoke(query)["result"])
```

**Output**:
```
🚀 Starting Local RAG Pipeline (2026 Pattern)

📄 Step 1: Loading PDF from manual.pdf
   ✓ Loaded 15 pages
   ✓ Split into 47 chunks

🧠 Step 2: Creating local embeddings
   Model: all-MiniLM-L6-v2 (~100MB, downloads once)
   ✓ Embedding model loaded

💾 Step 3: Creating new FAISS index
   ✓ Index saved to demo_faiss_index (reusable on next run)

🤖 Step 4: Initializing local LLM (Ollama)
   ✓ Connected to Ollama

❓ Question: What is the warranty period?

🔍 Searching FAISS index for relevant chunks...
💭 Generating answer with local LLM...

============================================================
ANSWER:
============================================================
The warranty period is 24 months from the date of purchase.

============================================================
SOURCES:
============================================================
[1] Page 12 from manual.pdf
    Warranty Information: This product is covered by a 
    comprehensive warranty for a period of twenty-four...
```

## 🌐 Method 2: Full Application (FastAPI + React)

### Start Backend

```bash
# Terminal 1
python main.py
```

The backend implements the same pattern:
- ✅ PyPDFLoader for parsing
- ✅ RecursiveCharacterTextSplitter for chunking
- ✅ HuggingFaceEmbeddings (all-MiniLM-L6-v2)
- ✅ FAISS with save_local/load_local
- ✅ Ollama via LangChain
- ✅ RetrievalQA chain

### Start Frontend

```bash
# Terminal 2
cd frontend-react
npm install
npm run dev
```

Open http://localhost:5173

### Features

- 📤 Upload multiple PDFs
- 💬 Chat interface
- 📚 Multi-document querying
- 💾 Persistent chat history
- 🎨 Dark/Light theme

## 🔍 Verify Everything Works

Check your setup:

```bash
python validate_implementation.py
```

## 📝 Code Structure

The application uses the **exact same components** as your reference code:

```
src/
├── core/
│   ├── document_processor.py   # PyPDFLoader + RecursiveCharacterTextSplitter
│   └── vector_store.py         # HuggingFaceEmbeddings + FAISS
├── models/
│   └── llm.py                  # Ollama (LangChain native)
└── api/
    └── routes.py               # RetrievalQA chain
```

### Key Files

1. **[src/core/document_processor.py](../src/core/document_processor.py)**
   - PyPDFLoader
   - RecursiveCharacterTextSplitter
   - Chunk size: 1000, overlap: 100

2. **[src/core/vector_store.py](../src/core/vector_store.py)**
   - HuggingFaceEmbeddings (all-MiniLM-L6-v2)
   - FAISS.from_documents()
   - save_local() / load_local()

3. **[src/models/llm.py](../src/models/llm.py)**
   - Ollama (LangChain integration)
   - No custom HTTP code needed

4. **[src/api/routes.py](../src/api/routes.py)**
   - RetrievalQA.from_chain_type()
   - Top-K retrieval (k=3)
   - Source document tracking

## 🎯 Why This Works for a Local App

### ✅ Privacy
- No data ever leaves your computer
- FAISS runs locally
- Ollama runs locally
- Embeddings generated locally

### ✅ Cost
- $0/month (completely free)
- No API usage fees
- No cloud costs

### ✅ Persistence
```python
# First run - creates index
vector_db = FAISS.from_documents(docs, embeddings)
vector_db.save_local("./faiss_db/session_123")

# Second run - instant load
vector_db = FAISS.load_local("./faiss_db/session_123", embeddings)
# No re-processing needed!
```

### ✅ Offline
- Works without internet (after first model download)
- all-MiniLM-L6-v2 downloads once (~100MB)
- Ollama models download once
- FAISS indices persist on disk

## 🔧 Configuration

Edit `.env` file:

```bash
# Enable/disable LLM (set to 0 for embeddings-only mode)
LLM_ENABLED=1

# Ollama server URL
LOCAL_API_URL=http://localhost:11434

# Model to use
DEFAULT_MODEL=llama3

# Embedding model
EMBEDDING_MODEL=all-MiniLM-L6-v2

# Text chunking
CHUNK_SIZE=1000
CHUNK_OVERLAP=100
```

## 🚨 Troubleshooting

### Ollama not responding

```bash
# Check if Ollama is running
curl http://localhost:11434/api/version

# If not, start it
ollama serve
```

### Model not found

```bash
# List available models
ollama list

# Pull model if missing
ollama pull llama3
```

### Embedding model not downloading

```python
# It will auto-download on first run
# Check ~/.cache/huggingface/hub/
```

### FAISS index issues

```bash
# Delete and recreate
rm -rf data/vector_dbs/
# Re-upload PDFs
```

## 📚 Next Steps

1. **Try different models**
   ```bash
   ollama pull gemma3:12b
   ollama pull deepseek-r1
   ollama pull mistral
   ```
   
   Update `.env`:
   ```bash
   DEFAULT_MODEL=gemma3:12b
   ```

2. **Adjust chunk size**
   
   Edit [src/core/config.py](../src/core/config.py):
   ```python
   CHUNK_SIZE = 500  # Smaller chunks = more precise
   CHUNK_OVERLAP = 50
   ```

3. **Use different embeddings**
   
   Try other models from Sentence-Transformers:
   - `all-mpnet-base-v2` (better quality, slower)
   - `paraphrase-MiniLM-L6-v2` (faster)
   - `multi-qa-MiniLM-L6-cos-v1` (optimized for Q&A)

4. **Read the architecture docs**
   
   See [docs/LOCAL_RAG_ARCHITECTURE.md](LOCAL_RAG_ARCHITECTURE.md) for deep dive

## 🎉 Success!

You now have a **100% local, privacy-first RAG system** following 2026 best practices!

**What you've built:**
- ✅ Local PDF-to-question app
- ✅ No external APIs
- ✅ Completely free
- ✅ Fully offline-capable
- ✅ Privacy-preserving
- ✅ Production-ready

**Architecture:**
```
PDF → PyPDFLoader → RecursiveCharacterTextSplitter → 
HuggingFaceEmbeddings → FAISS → Ollama → Answer
```

Enjoy! 🚀
