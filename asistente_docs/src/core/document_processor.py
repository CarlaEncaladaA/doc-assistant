"""
Document processing and text splitting functionality
"""
import hashlib
import re
from pathlib import Path
from typing import List, Optional, Tuple
import logging

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain.schema import Document

from .config import settings

# Configure logging
logger = logging.getLogger(__name__)


class DocumentProcessor:
    """Handles PDF loading and text processing"""

    def __init__(self):
        # Use RecursiveCharacterTextSplitter with tiktoken encoder for better chunking
        # This approach is more intelligent than simple character splitting
        self.text_splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP
        )

    def generate_document_id(self, file_path: Path) -> str:
        """Generate unique ID for a document based on its content (sin cargar todo a memoria)"""
        md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                md5.update(chunk)
        return md5.hexdigest()

    def load_pdf(self, file_path: Path) -> List[Document]:
        """Load and parse PDF document with preprocessing"""
        if not file_path.exists():
            raise FileNotFoundError(f"PDF file not found: {file_path}")

        if file_path.suffix.lower() != ".pdf":
            raise ValueError(f"File must be a PDF: {file_path}")

        try:
            loader = PyPDFLoader(str(file_path))
            documents = loader.load()

            if not documents:
                raise ValueError(f"No content found in PDF: {file_path}")

            # Preprocess documents: clean excessive whitespace
            for doc in documents:
                # Replace multiple whitespaces with single space
                doc.page_content = re.sub(r'\s+', ' ', doc.page_content.strip())
                
                # Clean metadata - remove potentially problematic fields
                if 'description' in doc.metadata:
                    doc.metadata.pop('description', None)

            logger.info(f"Successfully loaded PDF: {file_path.name} with {len(documents)} pages")
            return documents
            
        except Exception as e:
            logger.error(f"Error loading PDF {file_path}: {str(e)}")
            raise

    def split_documents(self, documents: List[Document]) -> List[Document]:
        """Split documents into smaller chunks with proper metadata"""
        try:
            chunks = self.text_splitter.split_documents(documents)
            logger.info(f"Split {len(documents)} documents into {len(chunks)} chunks")
            return chunks
        except Exception as e:
            logger.error(f"Error splitting documents: {str(e)}")
            raise

    def process_pdf(self, file_path: Path, doc_id: Optional[str] = None) -> Tuple[str, List[Document]]:
        """
        Complete PDF processing pipeline with improved error handling

        - Si llega doc_id (upload async), úsalo SIEMPRE (no recalcular).
        - Si no llega, genera hash (upload sync/global).
        
        Returns:
            Tuple[str, List[Document]]: (doc_id, processed_chunks)
        """
        try:
            if not doc_id:
                doc_id = self.generate_document_id(file_path)

            logger.info(f"Processing PDF: {file_path.name} with doc_id: {doc_id}")
            
            raw_documents = self.load_pdf(file_path)
            processed_docs = self.split_documents(raw_documents)

            # Add doc_id to metadata of each chunk for tracking
            for chunk in processed_docs:
                chunk.metadata['doc_id'] = doc_id
                chunk.metadata['filename'] = file_path.name

            logger.info(f"Successfully processed PDF {file_path.name}: {len(processed_docs)} chunks created")
            return doc_id, processed_docs
            
        except Exception as e:
            logger.error(f"Error processing PDF {file_path.name}: {str(e)}")
            raise

    def get_document_stats(self, documents: List[Document]) -> dict:
        """Get comprehensive statistics about processed documents"""
        if not documents:
            return {
                "total_chunks": 0,
                "total_characters": 0,
                "avg_chunk_size": 0,
                "min_chunk_size": 0,
                "max_chunk_size": 0
            }
        
        chunk_sizes = [len(doc.page_content) for doc in documents]
        total_chars = sum(chunk_sizes)
        
        return {
            "total_chunks": len(documents),
            "total_characters": total_chars,
            "avg_chunk_size": total_chars // len(documents),
            "min_chunk_size": min(chunk_sizes),
            "max_chunk_size": max(chunk_sizes)
        }