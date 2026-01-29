# src/services/chat_documents_service.py
"""
Chat-scoped document service for session-isolated PDF QA.
Handles upload, indexing, and querying of documents within chat sessions.
"""

import asyncio
import shutil
import time
import uuid
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

from fastapi import UploadFile, BackgroundTasks
from langchain.chains import RetrievalQA
from langchain.schema import Document

from ..core import settings, DocumentProcessor, VectorStoreManager
from ..core.chat_manager import ChatManager
from ..utils.llm import LocalAPILLM


# ============================================================
# ✅ Opción B PATCH:
# Retriever que consulta múltiples FAISS (1 por documento) y
# devuelve un top-k global para RetrievalQA
# ============================================================
try:
    from langchain_core.retrievers import BaseRetriever
except Exception:
    # compat por versiones viejas
    from langchain.schema import BaseRetriever


class MultiDocFAISSRetriever(BaseRetriever):
    """
    Retriever Opción B:
    - Abre el índice FAISS de cada doc_id (dentro del chat)
    - Hace similarity_search_with_score por doc
    - Junta todo y devuelve los top-k globales
    """

    def __init__(
        self,
        vector_store: VectorStoreManager,
        chat_id: str,
        doc_ids: List[str],
        k: int = 4,
    ):
        super().__init__()
        self.vector_store = vector_store
        self.chat_id = chat_id
        self.doc_ids = [d for d in (doc_ids or []) if d]
        self.k = int(k) if k else 4

    def _safe_similarity_search_with_score(self, vs, query: str, k: int):
        fn = getattr(vs, "similarity_search_with_score", None)
        if callable(fn):
            return fn(query, k=k)

        # fallback si la versión no tiene scores
        docs = vs.similarity_search(query, k=k)
        return [(d, 0.0) for d in docs]

    def get_relevant_documents(self, query: str) -> List[Document]:
        if not self.doc_ids:
            return []

        # recupera algunos por doc para tener “competencia” antes del top global
        per_doc = max(2, min(self.k, 6))

        scored: List[tuple[Document, float]] = []

        for doc_id in self.doc_ids:
            try:
                # ✅ requiere VectorStoreManager (Opción B) con load_vectorstore(chat_id, doc_id)
                vs = self.vector_store.load_vectorstore(self.chat_id, doc_id)
            except Exception:
                continue

            results = self._safe_similarity_search_with_score(vs, query, k=per_doc)

            for d, score in results:
                # asegurar metadata mínima (fuentes y conteo)
                d.metadata.setdefault("chat_session_id", self.chat_id)
                d.metadata.setdefault("document_id", doc_id)
                scored.append((d, float(score) if score is not None else 0.0))

        # menor score = más cercano (FAISS)
        scored.sort(key=lambda x: x[1])

        return [d for d, _ in scored[: self.k]]

    async def aget_relevant_documents(self, query: str) -> List[Document]:
        return self.get_relevant_documents(query)


class ChatDocumentsService:
    """
    Service for managing chat-session-scoped document operations.

    Features:
    - Session-isolated PDF storage in /uploads/chats/{chat_session_id}/pdfs/
    - Automatic document processing and chunking
    - Session-scoped FAISS indexing
    - MongoDB metadata persistence
    - Session-isolated querying with RetrievalQA

    Guarantees:
    - Documents uploaded in a session are ONLY searchable within that session
    - No cross-session data leakage
    - Persistent storage with reload on app restart
    """

    def __init__(self):
        """Initialize service with required dependencies."""
        self.processor = DocumentProcessor()
        self.vector_store = VectorStoreManager()
        self.chat_manager = ChatManager()
        self.llm = LocalAPILLM()

        # Base upload directory
        self.upload_base = settings.UPLOAD_DIR
        self.upload_base.mkdir(parents=True, exist_ok=True)

    def _get_session_pdf_dir(self, chat_id: str) -> Path:
        """
        Get the session-specific PDF storage directory.

        Args:
            chat_id: Chat session identifier

        Returns:
            Path to session's PDF directory: /uploads/chats/{chat_id}/pdfs/
        """
        session_dir = self.upload_base / "chats" / chat_id / "pdfs"
        session_dir.mkdir(parents=True, exist_ok=True)
        return session_dir

    async def upload_and_index_pdf(
        self,
        chat_id: str,
        file: UploadFile,
        doc_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Upload and index a PDF for a specific chat session.

        Workflow:
        1. Validate PDF file
        2. Save to session-specific directory
        3. Process PDF: extract text and create chunks
        4. Generate embeddings and create/update FAISS index
        5. Store metadata in MongoDB
        6. Clean up temporary files (2026 standard: only keep vectors)

        Args:
            chat_id: Chat session identifier (isolation key)
            file: Uploaded PDF file
            doc_id: Optional custom document ID

        Returns:
            Dict with:
            - document_id: Unique identifier
            - filename: Original filename
            - chunks_created: Number of text chunks
            - processing_time: Time taken in seconds
            - status: "success" or "error"

        Raises:
            ValueError: If file is not a PDF or is empty
        """
        start_time = time.time()

        # Validate PDF
        if not file.filename or not file.filename.lower().endswith('.pdf'):
            raise ValueError("Only PDF files are supported")

        filename = file.filename

        # Sanitize filename to prevent path traversal and invalid characters
        filename = re.sub(r'[^a-zA-Z0-9\._-]', '_', filename)

        # Generate document ID if not provided
        if not doc_id:
            doc_id = f"doc_{uuid.uuid4().hex[:16]}"

        # Save PDF to session-specific directory
        session_pdf_dir = self._get_session_pdf_dir(chat_id)
        pdf_path = session_pdf_dir / f"{doc_id}_{filename}"

        try:
            # Ensure parent directories exist
            pdf_path.parent.mkdir(parents=True, exist_ok=True)

            # Write uploaded file to disk
            with open(pdf_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)

            # Process PDF: load, chunk, add metadata
            doc_id, chunks = self.processor.process_pdf(
                pdf_path=pdf_path,
                doc_id=doc_id,
                chat_session_id=chat_id
            )

            # Create/update FAISS vector store for this session
            self.vector_store.create_vector_store(
                session_id=chat_id,
                doc_id=doc_id,
                chunks=chunks,
                filename=filename
            )

            # Store metadata in MongoDB (via chat_manager)
            self.chat_manager.attach_document_to_chat(
                chat_id=chat_id,
                doc_id=doc_id,
                filename=filename,
                chunks_created=len(chunks)
            )

            # 2026 Standard: Delete PDF after creating embeddings
            # Only keep vector store, not original file
            try:
                if pdf_path.exists():
                    pdf_path.unlink()
            except Exception as e:
                # Non-critical: log but don't fail
                print(f"Warning: Could not delete PDF after indexing: {e}")

            processing_time = time.time() - start_time

            return {
                "status": "success",
                "document_id": doc_id,
                "filename": filename,
                "chunks_created": len(chunks),
                "processing_time": processing_time,
                "message": f"Document '{filename}' successfully processed: PDF → Text → {len(chunks)} Chunks → Embeddings → Vector DB (FAISS)"
            }

        except Exception as e:
            # Cleanup on error
            try:
                if pdf_path.exists():
                    pdf_path.unlink()
            except Exception:
                pass

            raise ValueError(f"Failed to process PDF: {str(e)}")

    # ============================================================
    # ✅ Opción B PATCH:
    # Reemplazo total del query_chat_documents para:
    # - usar doc_ids del front (si vienen)
    # - si no vienen, usa Mongo (chat_manager.get_documents_for_chat)
    # - consultar FAISS por documento (no índice global por chat)
    # - evitar mezcla y respuestas “random”
    # ============================================================
    def query_chat_documents(
        self,
        chat_id: str,
        question: str,
        doc_ids: Optional[List[str]] = None,
        k: int = 4,
    ) -> Dict[str, Any]:
        start_time = time.time()

        if not question or not question.strip():
            raise ValueError("Question cannot be empty")

        # ✅ Respeta doc_ids del front (QueryBox los manda)
        effective_doc_ids = doc_ids or self.chat_manager.get_documents_for_chat(chat_id)

        if not effective_doc_ids:
            raise FileNotFoundError(
                "No documents have been uploaded to this chat session yet. "
                "Please upload a PDF document first."
            )

        try:
            # Retriever multi-doc (FAISS por doc)
            retriever = MultiDocFAISSRetriever(
                vector_store=self.vector_store,
                chat_id=chat_id,
                doc_ids=effective_doc_ids,
                k=k,
            )

            qa_chain = RetrievalQA.from_chain_type(
                llm=self.llm,
                chain_type="stuff",
                retriever=retriever,
                return_source_documents=True,
            )

            result = qa_chain({"query": question})

            answer = (result.get("result") or "").strip()
            source_docs = result.get("source_documents") or []

            sources = sorted(list(set(d.metadata.get("filename", "Unknown") for d in source_docs)))
            used_doc_ids = sorted(list(set(
                d.metadata.get("document_id")
                for d in source_docs
                if d.metadata.get("document_id")
            )))

            return {
                "answer": answer,
                "sources": sources,
                "doc_count": len(used_doc_ids),
                "processing_time": time.time() - start_time,
                "session_id": chat_id,
            }

        except FileNotFoundError:
            raise FileNotFoundError(
                "No documents have been uploaded to this chat session yet. "
                "Please upload a PDF document first."
            )
        except Exception as e:
            raise ValueError(f"Query failed: {str(e)}")

    def list_session_documents(
        self,
        chat_id: str,
    ) -> List[Dict[str, Any]]:
        """
        List all documents indexed in a chat session.

        Args:
            chat_id: Chat session identifier

        Returns:
            List of document info dicts with:
            - document_id
            - filename
            - num_chunks
            - indexed_at
            - status
        """
        # Get document IDs from chat manager (MongoDB)
        doc_ids = self.chat_manager.get_documents_for_chat(chat_id)

        documents = []
        for doc_id in doc_ids:
            metadata = self.vector_store.get_document_metadata(
                chat_id,
                doc_id
            )
            if metadata:
                documents.append(metadata)

        return documents

    def get_chat_documents(self, chat_id: str) -> List[Dict[str, Any]]:
        """
        Alias for list_session_documents for API compatibility.
        """
        return self.list_session_documents(chat_id)

    def delete_session_document(
        self,
        chat_id: str,
        doc_id: str,
    ) -> bool:
        """
        Delete a document from a chat session.

        Note: This only removes metadata. FAISS doesn't support
        removing individual documents easily, so the full session
        index would need to be rebuilt to truly remove vectors.

        Args:
            chat_id: Chat session identifier
            doc_id: Document identifier

        Returns:
            True if deletion successful
        """
        # Remove from MongoDB
        # Note: chat_manager doesn't have remove_single_doc method yet
        # This would need to be added to ChatManager/ChatRepository

        # Remove metadata from vector store
        self.vector_store.delete_vector_store(
            chat_id,
            doc_id
        )

        return True

    async def delete_chat_document(self, chat_id: str, doc_id: str) -> bool:
        """
        Alias for delete_session_document for API compatibility.
        """
        return self.delete_session_document(chat_id, doc_id)

    async def index_chat_documents(self, chat_id: str, background_tasks: BackgroundTasks) -> Dict[str, Any]:
        """
        Index all documents for a chat session.
        This is a placeholder - actual implementation would re-index all documents.
        """
        # Placeholder implementation
        return {
            "status": "success",
            "message": "Indexing completed (placeholder)"
        }

    async def upload_and_index_folder(
        self,
        chat_id: str,
        files: List[UploadFile],
    ) -> Dict[str, Any]:
        """
        Upload and index multiple PDFs for a chat session (folder upload).

        Args:
            chat_id: Chat session identifier
            files: List of uploaded PDF files

        Returns:
            Dict with:
            - total_files: Number of files processed
            - successful: Number successfully indexed
            - failed: Number that failed
            - documents: List of document IDs created
        """
        results = {
            "total_files": len(files),
            "successful": 0,
            "failed": 0,
            "documents": []
        }

        for file in files:
            try:
                result = await self.upload_and_index_pdf(
                    chat_id=chat_id,
                    file=file
                )
                results["successful"] += 1
                results["documents"].append({
                    "id": result["document_id"],
                    "filename": result["filename"]
                })
            except Exception as e:
                results["failed"] += 1
                print(f"Failed to index {file.filename}: {e}")

        return results