# src/services/chat_documents_service_backup.py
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
# ✅ Opción B: Retriever robusto multi-doc (2 etapas)
# - Etapa 1: elige top-docs candidatos por score mínimo
# - Etapa 2: busca más profundo en esos docs y arma top-k global
# - Soporta similarity_search_with_score y relevance_scores
# ============================================================
try:
    from langchain_core.retrievers import BaseRetriever
except Exception:
    from langchain.schema import BaseRetriever

#try:
    #from langchain.prompts import PromptTemplate
#except Exception:
    #PromptTemplate = None  # si tu versión no lo tiene, igual funciona sin prompt custom

try:
    from langchain.prompts import PromptTemplate
except Exception:
    PromptTemplate = None


class MultiDocFAISSRetriever(BaseRetriever):
    """
    Retriever Opción B (robusto):
    - Abre el índice FAISS de cada doc_id (dentro del chat)
    - Etapa 1: ranking de docs por score mínimo (top_docs)
    - Etapa 2: búsqueda profunda en esos docs, top-k global de chunks
    """

    # ✅ Campos Pydantic (evita el error "object has no field ...")
    vector_store: Any
    chat_id: str
    doc_ids: List[str]
    k: int = 10
    per_doc_k: int = 12
    top_docs: int = 10
    fetch_k_multiplier: int = 4

    class Config:
        arbitrary_types_allowed = True
        extra = "allow"

    def _safe_similarity_search_with_score(self, vs, query: str, k: int):
        fn = getattr(vs, "similarity_search_with_score", None)
        if callable(fn):
            return fn(query, k=k)

        fn2 = getattr(vs, "similarity_search_with_relevance_scores", None)
        if callable(fn2):
            pairs = fn2(query, k=k)
            # relevance: mayor = mejor -> lo invertimos para que "menor = mejor"
            return [(d, 1.0 - float(rel)) for d, rel in pairs]

        docs = vs.similarity_search(query, k=k)
        return [(d, 0.0) for d in docs]

    def _rank_docs_by_best_hit(self, query: str, doc_ids: List[str]) -> List[str]:
        """
        Etapa 1: calcula el mejor score por doc y devuelve doc_ids ordenados.
        """
        best_per_doc: List[Tuple[str, float]] = []

        quick_k = 2  # solo para decidir candidatos

        for doc_id in doc_ids:
            try:
                vs = self.vector_store.load_vectorstore(self.chat_id, doc_id)
            except Exception:
                continue

            hits = self._safe_similarity_search_with_score(vs, query, k=quick_k)
            if not hits:
                continue

            # mejor (menor) score del doc
            best_score = min(float(s) if s is not None else 0.0 for _, s in hits)
            best_per_doc.append((doc_id, best_score))

        best_per_doc.sort(key=lambda x: x[1])  # menor = mejor
        return [doc_id for doc_id, _ in best_per_doc]

    def get_relevant_documents(self, query: str) -> List[Document]:
        ids = [d for d in (self.doc_ids or []) if d]
        if not ids:
            return []

        # ---------
        # Etapa 1: si hay muchos docs, filtra candidatos (top_docs)
        # ---------
        ordered = self._rank_docs_by_best_hit(query, ids)
        if not ordered:
            return []

        top_docs = int(self.top_docs) if self.top_docs else min(10, len(ordered))
        candidate_doc_ids = ordered[: min(top_docs, len(ordered))]

        # ---------
        # Etapa 2: búsqueda profunda en docs candidatos
        # ---------
        per_doc = int(self.per_doc_k) if self.per_doc_k else 12
        per_doc = max(4, min(per_doc, 30))

        # fetch_k real para tener “competencia” (reduce random)
        fetch_k = per_doc * max(1, int(self.fetch_k_multiplier))

        scored: List[Tuple[Document, float]] = []

        for doc_id in candidate_doc_ids:
            try:
                vs = self.vector_store.load_vectorstore(self.chat_id, doc_id)
            except Exception:
                continue

            hits = self._safe_similarity_search_with_score(vs, query, k=fetch_k)

            for d, score in hits:
                # metadata mínima consistente
                if not getattr(d, "metadata", None):
                    d.metadata = {}
                d.metadata.setdefault("chat_session_id", self.chat_id)
                d.metadata.setdefault("document_id", doc_id)
                scored.append((d, float(score) if score is not None else 0.0))

        if not scored:
            return []

        # menor score = mejor
        scored.sort(key=lambda x: x[1])

        # Top-k global final (no más de FOLDER_TOP_CHUNKS)
        final_k = int(self.k) if self.k else 10
        final_k = max(4, min(final_k, getattr(settings, "FOLDER_TOP_CHUNKS", 20)))

        return [d for d, _ in scored[:final_k]]

    async def aget_relevant_documents(self, query: str) -> List[Document]:
        return self.get_relevant_documents(query)


class ChatDocumentsService:
    """
    Service for managing chat-session-scoped document operations.
    """

    def __init__(self):
        self.processor = DocumentProcessor()
        self.vector_store = VectorStoreManager()
        self.chat_manager = ChatManager()
        self.llm = LocalAPILLM()

        self.upload_base = settings.UPLOAD_DIR
        self.upload_base.mkdir(parents=True, exist_ok=True)

    def _get_session_pdf_dir(self, chat_id: str) -> Path:
        session_dir = self.upload_base / "chats" / chat_id / "pdfs"
        session_dir.mkdir(parents=True, exist_ok=True)
        return session_dir

    async def upload_and_index_pdf(
        self,
        chat_id: str,
        file: UploadFile,
        doc_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        start_time = time.time()

        if not file.filename or not file.filename.lower().endswith(".pdf"):
            raise ValueError("Only PDF files are supported")

        filename = re.sub(r"[^a-zA-Z0-9\._-]", "_", file.filename)

        if not doc_id:
            doc_id = f"doc_{uuid.uuid4().hex[:16]}"

        session_pdf_dir = self._get_session_pdf_dir(chat_id)
        pdf_path = session_pdf_dir / f"{doc_id}_{filename}"

        try:
            pdf_path.parent.mkdir(parents=True, exist_ok=True)

            with open(pdf_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)

            # Procesar PDF -> chunks
            doc_id, chunks = self.processor.process_pdf(
                pdf_path=pdf_path,
                doc_id=doc_id,
                chat_session_id=chat_id,
            )

            # ✅ Opción B: guardar FAISS por documento
            self.vector_store.create_vector_store(
                session_id=chat_id,
                doc_id=doc_id,
                chunks=chunks,
                filename=filename,  # importante: nombre original
            )

            # Mongo: asociar doc al chat
            self.chat_manager.attach_document_to_chat(
                chat_id=chat_id,
                doc_id=doc_id,
                filename=filename,
                chunks_created=len(chunks),
            )

            # borrar PDF (solo vectores)
            try:
                if pdf_path.exists():
                    pdf_path.unlink()
            except Exception as e:
                print(f"Warning: Could not delete PDF after indexing: {e}")

            return {
                "status": "success",
                "document_id": doc_id,
                "filename": filename,
                "chunks_created": len(chunks),
                "processing_time": time.time() - start_time,
                "message": (
                    f"Document '{filename}' successfully processed: "
                    f"PDF → Text → {len(chunks)} Chunks → Embeddings → Vector DB (FAISS)"
                ),
            }

        except Exception as e:
            try:
                if pdf_path.exists():
                    pdf_path.unlink()
            except Exception:
                pass
            raise ValueError(f"Failed to process PDF: {str(e)}")

    # ============================================================
    # ✅ Opción B: query robusta (2 etapas) + límites razonables
    # ============================================================
    from typing import Optional, List, Dict, Any
from langchain.chains import RetrievalQA

try:
    from langchain.prompts import PromptTemplate
except Exception:
    PromptTemplate = None


def query_chat_documents(
    self,
    chat_id: str,
    question: str,
    doc_ids: Optional[List[str]] = None,
    k: int = 20,
) -> Dict[str, Any]:
    start_time = time.time()

    if not question or not question.strip():
        raise ValueError("Question cannot be empty")

    try:
        effective_doc_ids = doc_ids or self.chat_manager.get_documents_for_chat(chat_id)

        # como tu repo devuelve List[str], esto es suficiente
        effective_doc_ids = [d for d in (effective_doc_ids or []) if isinstance(d, str) and d.strip()]

        if not effective_doc_ids:
            raise FileNotFoundError(
                "No documents have been uploaded to this chat session yet. Please upload a PDF document first."
            )

        top_docs = getattr(settings, "FOLDER_TOP_DOCS", 10)
        top_chunks = getattr(settings, "FOLDER_TOP_CHUNKS", 20)

        retriever = MultiDocFAISSRetriever(
            vector_store=self.vector_store,
            chat_id=chat_id,
            doc_ids=effective_doc_ids,
            k=min(int(k) if k else 20, top_chunks),
            per_doc_k=16,
            top_docs=top_docs,
            fetch_k_multiplier=3,
        )

        chain_kwargs = {}
        if PromptTemplate is not None:
            prompt = PromptTemplate(
                input_variables=["context", "question"],
                template=(
                    "Eres un asistente de consulta de documentos PDF.\n"
                    "Responde usando SOLO el CONTEXTO proporcionado.\n"
                    "Si no está en el contexto, responde exactamente:\n"
                    "\"No se encontró esa información en los documentos proporcionados.\".\n"
                    "No inventes datos.\n\n"
                    "CONTEXTO:\n{context}\n\n"
                    "PREGUNTA:\n{question}\n\n"
                    "RESPUESTA (en español):"
                ),
            )
            chain_kwargs["prompt"] = prompt

        qa_chain = RetrievalQA.from_chain_type(
            llm=self.llm,
            chain_type="stuff",
            retriever=retriever,
            return_source_documents=True,
            chain_type_kwargs=chain_kwargs,
        )

        result = qa_chain({"query": question})

        answer = (result.get("result") or "").strip()
        source_docs = result.get("source_documents") or []

        sources = sorted(list(set((d.metadata or {}).get("filename", "Unknown") for d in source_docs)))

        doc_ids_used = set(
            (d.metadata or {}).get("document_id")
            for d in source_docs
            if (d.metadata or {}).get("document_id")
        )

        return {
            "answer": answer,
            "sources": sources,
            "doc_count": len(doc_ids_used),
            "processing_time": time.time() - start_time,
            "session_id": chat_id,
        }

    except FileNotFoundError:
        raise
    except Exception as e:
        raise ValueError(f"Query failed: {str(e)}")

    def list_session_documents(self, chat_id: str) -> List[Dict[str, Any]]:
        doc_ids = self.chat_manager.get_documents_for_chat(chat_id)

        documents = []
        for doc_id in doc_ids:
            metadata = self.vector_store.get_document_metadata(chat_id, doc_id)
            if metadata:
                documents.append(metadata)

        return documents

    def get_chat_documents(self, chat_id: str) -> List[Dict[str, Any]]:
        return self.list_session_documents(chat_id)

    def delete_session_document(self, chat_id: str, doc_id: str) -> bool:
        self.vector_store.delete_vector_store(chat_id, doc_id)
        return True

    async def delete_chat_document(self, chat_id: str, doc_id: str) -> bool:
        return self.delete_session_document(chat_id, doc_id)

    async def index_chat_documents(self, chat_id: str, background_tasks: BackgroundTasks) -> Dict[str, Any]:
        return {"status": "success", "message": "Indexing completed (placeholder)"}

    async def upload_and_index_folder(self, chat_id: str, files: List[UploadFile]) -> Dict[str, Any]:
        results = {"total_files": len(files), "successful": 0, "failed": 0, "documents": []}

        for file in files:
            try:
                result = await self.upload_and_index_pdf(chat_id=chat_id, file=file)
                results["successful"] += 1
                results["documents"].append({"id": result["document_id"], "filename": result["filename"]})
            except Exception as e:
                results["failed"] += 1
                print(f"Failed to index {file.filename}: {e}")

        return results