# src/core/document_processor.py
"""
Document processing service for PDF loading, text extraction, and chunking.
Supports session-aware metadata attachment for chat-scoped document QA.
"""

import hashlib
import uuid
from pathlib import Path
from typing import List, Optional, Tuple

from langchain.schema import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader

from .config import settings


class DocumentProcessor:
    """
    Handles PDF document loading, text extraction, and chunking.
    
    Features:
    - Load PDFs using PyPDFLoader
    - Extract and chunk text using RecursiveCharacterTextSplitter
    - Attach session-aware metadata (chat_session_id, document_id, chunk_index)
    - Generate deterministic document IDs from file content
    """

    def __init__(self):
        """Initialize the document processor with configured chunking settings."""
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

    def process_pdf(
        self,
        pdf_path: Path,
        doc_id: Optional[str] = None,
        chat_session_id: Optional[str] = None,
    ) -> Tuple[str, List[Document]]:
        """
        Process a PDF file: load, extract text, chunk, and add metadata.

        Args:
            pdf_path: Path to the PDF file to process
            doc_id: Optional custom document ID (generates from content hash if not provided)
            chat_session_id: Optional chat session ID for session-scoped documents

        Returns:
            Tuple of (document_id, list_of_chunks)
            Each chunk is a LangChain Document with metadata:
            - chat_session_id: The chat session this document belongs to
            - document_id: Unique identifier for this document
            - filename: Original filename
            - chunk_index: Index of this chunk within the document
            - source_path: Path to the original PDF file
            - page: Page number (if available)

        Raises:
            FileNotFoundError: If PDF file doesn't exist
            ValueError: If PDF is empty or unreadable
        """
        pdf_path = Path(pdf_path)
        
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")

        # Load PDF using LangChain's PyPDFLoader
        loader = PyPDFLoader(str(pdf_path))
        pages = loader.load()

        if not pages:
            raise ValueError(f"PDF file is empty or unreadable: {pdf_path}")

        # Generate document ID from content hash if not provided
        if not doc_id:
            # Create deterministic ID from file content
            content_hash = self._generate_content_hash(pages)
            doc_id = f"doc_{content_hash[:16]}"

        # Split pages into chunks
        chunks = self.text_splitter.split_documents(pages)

        if not chunks:
            raise ValueError(f"No text chunks extracted from PDF: {pdf_path}")

        # Attach session-aware metadata to each chunk
        filename = pdf_path.name
        for idx, chunk in enumerate(chunks):
            # Preserve existing metadata and add our custom fields
            chunk.metadata.update({
                "document_id": doc_id,
                "filename": filename,
                "chunk_index": idx,
                "source_path": str(pdf_path),
            })
            
            # Add chat_session_id if provided (for session-scoped documents)
            if chat_session_id:
                chunk.metadata["chat_session_id"] = chat_session_id

        return doc_id, chunks

    def _generate_content_hash(self, pages: List[Document]) -> str:
        """
        Generate a deterministic hash from document content.
        
        Args:
            pages: List of Document objects from PDF loader
            
        Returns:
            Hexadecimal hash string
        """
        # Combine all page content
        combined_text = "".join(page.page_content for page in pages)
        
        # Generate SHA-256 hash
        content_bytes = combined_text.encode('utf-8')
        hash_obj = hashlib.sha256(content_bytes)
        
        return hash_obj.hexdigest()

    def estimate_chunks(
        self,
        text: str,
    ) -> int:
        """
        Estimate the number of chunks that will be created from text.
        
        Args:
            text: Input text to estimate
            
        Returns:
            Estimated number of chunks
        """
        # Simple estimation based on text length and chunk size
        estimated = len(text) // settings.CHUNK_SIZE
        return max(1, estimated)  # At least 1 chunk
