"""PDF loading and KISS chunking (~1000 chars, priority \n\n -> \n -> space)."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import List, Optional, Tuple

import fitz  # PyMuPDF
from langchain.schema import Document

from .config import settings


def _chunk_text(text: str, chunk_size: int = 1000) -> List[str]:
    """Chunk text respecting sentence boundaries and separators.

    Priority: double newline, newline, space. Falls back to hard cut.
    """
    chunks: List[str] = []
    remaining = text.strip()

    while remaining:
        if len(remaining) <= chunk_size:
            chunks.append(remaining)
            break

        split_idx = None
        for sep in ["\n\n", "\n", " "]:
            idx = remaining.rfind(sep, 0, chunk_size)
            if idx != -1:
                split_idx = idx + len(sep)
                break

        if split_idx is None or split_idx <= 0:
            split_idx = chunk_size

        chunk = remaining[:split_idx].strip()
        if chunk:
            chunks.append(chunk)
        remaining = remaining[split_idx:].lstrip()

    return chunks


class DocumentProcessor:
    """Handles PDF loading and chunking for RAG."""

    def __init__(self):
        self.chunk_size = settings.CHUNK_SIZE or 1000

    def generate_document_id(self, file_path: Path) -> str:
        md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                md5.update(chunk)
        return md5.hexdigest()

    def load_pdf(self, file_path: Path) -> List[Document]:
        if not file_path.exists():
            raise FileNotFoundError(f"PDF file not found: {file_path}")
        if file_path.suffix.lower() != ".pdf":
            raise ValueError(f"File must be a PDF: {file_path}")

        doc = fitz.open(file_path)
        documents: List[Document] = []
        for page_index in range(doc.page_count):
            page = doc.load_page(page_index)
            text = page.get_text("text") or ""
            if not text.strip():
                continue
            documents.append(
                Document(
                    page_content=text,
                    metadata={
                        "source": str(file_path),
                        "page": page_index,
                        "filename": file_path.name,
                    },
                )
            )
        doc.close()

        if not documents:
            raise ValueError(f"No content found in PDF: {file_path}")

        return documents

    def split_documents(self, documents: List[Document]) -> List[Document]:
        chunks: List[Document] = []
        for doc in documents:
            for idx, chunk in enumerate(_chunk_text(doc.page_content, self.chunk_size)):
                meta = dict(doc.metadata)
                meta.update({"chunk": idx})
                chunks.append(Document(page_content=chunk, metadata=meta))
        return chunks

    def process_pdf(self, file_path: Path, doc_id: Optional[str] = None) -> Tuple[str, List[Document]]:
        if not doc_id:
            doc_id = self.generate_document_id(file_path)

        raw_documents = self.load_pdf(file_path)
        processed_docs = self.split_documents(raw_documents)
        return doc_id, processed_docs

    def get_document_stats(self, documents: List[Document]) -> dict:
        total_chars = sum(len(doc.page_content) for doc in documents)
        return {
            "total_chunks": len(documents),
            "total_characters": total_chars,
            "avg_chunk_size": total_chars // len(documents) if documents else 0,
        }