#!/usr/bin/env python3
"""
2026 Local-First RAG Demo Script
=================================

This script demonstrates the exact pattern for building a 100% local
PDF-to-question app without external APIs.

Requirements:
1. Ollama running locally: `ollama pull llama3`
2. Python dependencies: `pip install -r requirements.txt`

Usage:
    python scripts/demo_local_rag.py path/to/document.pdf "Your question here"
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_community.llms import Ollama
from langchain.chains import RetrievalQA


def local_rag_pipeline(pdf_path: str, question: str, index_path: str = "demo_faiss_index"):
    """
    Complete local RAG pipeline following 2026 best practices.
    
    Pipeline Steps:
    1. LOAD & CHUNK - Read PDF and split into manageable pieces
    2. LOCAL EMBEDDINGS - Convert text to vectors using HuggingFace
    3. SAVE TO FAISS - Persist vectors locally for reuse
    4. LOCAL QUERYING - Use Ollama for reasoning
    
    Args:
        pdf_path: Path to PDF file
        question: Question to ask about the PDF
        index_path: Path to save/load FAISS index
    
    Returns:
        Dictionary with answer and sources
    """
    
    print("🚀 Starting Local RAG Pipeline (2026 Pattern)\n")
    
    # ============================================================
    # STEP 1: LOAD & CHUNK
    # ============================================================
    print(f"📄 Step 1: Loading PDF from {pdf_path}")
    
    loader = PyPDFLoader(pdf_path)
    pages = loader.load()
    
    print(f"   ✓ Loaded {len(pages)} pages")
    
    # Recursive splitting ensures we don't cut words/sentences
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=100
    )
    docs = text_splitter.split_documents(pages)
    
    print(f"   ✓ Split into {len(docs)} chunks\n")
    
    # ============================================================
    # STEP 2: LOCAL EMBEDDINGS (No API key needed)
    # ============================================================
    print("🧠 Step 2: Creating local embeddings")
    print("   Model: all-MiniLM-L6-v2 (~100MB, downloads once)")
    
    embeddings = HuggingFaceEmbeddings(
        model_name="all-MiniLM-L6-v2",
        model_kwargs={'device': 'cpu'},
        encode_kwargs={'normalize_embeddings': True}
    )
    
    print("   ✓ Embedding model loaded\n")
    
    # ============================================================
    # STEP 3: SAVE TO FAISS
    # ============================================================
    index_dir = Path(index_path)
    
    if index_dir.exists():
        print(f"💾 Step 3: Loading existing FAISS index from {index_path}")
        vector_db = FAISS.load_local(
            str(index_dir),
            embeddings,
            allow_dangerous_deserialization=True
        )
        print("   ✓ Index loaded from disk (no re-processing needed)\n")
    else:
        print(f"💾 Step 3: Creating new FAISS index")
        vector_db = FAISS.from_documents(docs, embeddings)
        vector_db.save_local(str(index_dir))
        print(f"   ✓ Index saved to {index_path} (reusable on next run)\n")
    
    # ============================================================
    # STEP 4: LOCAL QUERYING (Using Ollama)
    # ============================================================
    print("🤖 Step 4: Initializing local LLM (Ollama)")
    print("   Ensure Ollama is running: `ollama serve`")
    
    try:
        llm = Ollama(
            model="llama3",  # or "gemma3:12b", "deepseek-r1", etc.
            base_url="http://localhost:11434",
            temperature=0.7
        )
        print("   ✓ Connected to Ollama\n")
    except Exception as e:
        print(f"   ✗ Failed to connect to Ollama: {e}")
        print("   Make sure Ollama is running and model is downloaded:")
        print("     1. ollama serve")
        print("     2. ollama pull llama3")
        return None
    
    # ============================================================
    # Create RetrievalQA Chain
    # ============================================================
    print(f"❓ Question: {question}\n")
    print("🔍 Searching FAISS index for relevant chunks...")
    
    qa_chain = RetrievalQA.from_chain_type(
        llm=llm,
        chain_type="stuff",  # Simple concatenation of retrieved docs
        retriever=vector_db.as_retriever(search_kwargs={"k": 3}),
        return_source_documents=True
    )
    
    # ============================================================
    # Get Answer
    # ============================================================
    print("💭 Generating answer with local LLM...\n")
    
    result = qa_chain.invoke({"query": question})
    
    # ============================================================
    # Display Results
    # ============================================================
    print("="*60)
    print("ANSWER:")
    print("="*60)
    print(result["result"])
    print("\n" + "="*60)
    print("SOURCES:")
    print("="*60)
    
    for i, doc in enumerate(result["source_documents"], 1):
        page = doc.metadata.get("page", "?")
        source = doc.metadata.get("source", "Unknown")
        print(f"\n[{i}] Page {page} from {Path(source).name}")
        print(f"    {doc.page_content[:150]}...")
    
    print("\n" + "="*60)
    print("✅ Pipeline Complete!")
    print("="*60)
    print("\nKey Benefits:")
    print("  🔒 Privacy: No data left your computer")
    print("  💰 Cost: Completely free (no API fees)")
    print("  💾 Persistence: Index saved for instant reuse")
    print("  🌐 Offline: Works without internet\n")
    
    return result


def main():
    """CLI entry point"""
    
    if len(sys.argv) < 3:
        print("Usage: python scripts/demo_local_rag.py <pdf_path> <question>")
        print("\nExample:")
        print('  python scripts/demo_local_rag.py manual.pdf "What is the warranty period?"')
        sys.exit(1)
    
    pdf_path = sys.argv[1]
    question = sys.argv[2]
    
    if not Path(pdf_path).exists():
        print(f"❌ Error: PDF file not found: {pdf_path}")
        sys.exit(1)
    
    local_rag_pipeline(pdf_path, question)


if __name__ == "__main__":
    main()
