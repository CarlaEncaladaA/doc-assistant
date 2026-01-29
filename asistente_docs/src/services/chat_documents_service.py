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

from ..core import settings, DocumentProcessor, VectorStoreManager
from ..core.chat_manager import ChatManager
from ..utils.llm import LocalAPILLM

# ✅ PromptTemplate (lo usas en query_chat_documents)
from langchain.prompts import PromptTemplate

# ============================================================
# ✅ Opción B: Retriever multi-doc robusto:
# 1) elige TOP DOCS por score (reduce "random" con muchos PDFs)
# 2) trae chunks por doc y arma top-k global
# 3) dedup para evitar repetidos
# ============================================================
try:
    from langchain_core.retrievers import BaseRetriever
except Exception:
    from langchain.schema import BaseRetriever

from langchain.schema import Document

try:
    from pydantic import Field
except Exception:
    Field = None  # fallback por si tu entorno no lo tiene (raro)


class MultiDocFAISSRetriever(BaseRetriever):
    """
    Retriever Opción B:
    - Preselecciona documentos candidatos (TOP DOCS) según score
    - Recupera chunks por documento (FAISS por doc)
    - Junta y devuelve top-k global
    """

    # ⚠️ BaseRetriever es Pydantic -> define campos como atributos tipados
    vector_store: Any
    chat_id: str
    doc_ids: List[str] = Field(default_factory=list) if Field else []
    k: int = 10
    per_doc_k: int = 12
    fetch_k_multiplier: int = 4
    top_docs: Optional[int] = None  # si None, usa settings.FOLDER_TOP_DOCS
    use_mmr: bool = True  # si FAISS soporta MMR, úsalo

    class Config:
        arbitrary_types_allowed = True
        extra = "allow"

    # -----------------------------
    # helpers: similarity con score
    # -----------------------------
    def _safe_similarity_search_with_score(self, vs, query: str, k: int) -> List[Tuple[Document, float]]:
        """
        Devuelve [(doc, score)], donde menor score = más parecido.
        Compatible con varias versiones.
        """
        fn = getattr(vs, "similarity_search_with_score", None)
        if callable(fn):
            return [(d, float(s) if s is not None else 0.0) for d, s in fn(query, k=k)]

        fn2 = getattr(vs, "similarity_search_with_relevance_scores", None)
        if callable(fn2):
            pairs = fn2(query, k=k)
            # relevance: mayor = mejor -> invierto a "distancia"
            return [(d, 1.0 - float(rel)) for d, rel in pairs]

        docs = vs.similarity_search(query, k=k)
        return [(d, 0.0) for d in docs]

    def _safe_mmr(self, vs, query: str, k: int, fetch_k: int) -> List[Document]:
        """
        MMR si está disponible. Si no, cae a similarity normal.
        """
        fn = getattr(vs, "max_marginal_relevance_search", None)
        if callable(fn):
            try:
                return fn(query, k=k, fetch_k=fetch_k)
            except TypeError:
                # algunas versiones no aceptan fetch_k
                return fn(query, k=k)

        # fallback
        return [d for d, _ in self._safe_similarity_search_with_score(vs, query, k=k)]

    # -----------------------------
    # 1) Selección TOP DOCS
    # -----------------------------
    def _select_top_docs(self, query: str, ids: List[str]) -> List[str]:
        """
        Rankea doc_ids por el mejor score (top-1) y devuelve top N.
        Esto reduce mucho el "random" cuando hay muchos PDFs.
        """
        top_n = self.top_docs if self.top_docs is not None else getattr(settings, "FOLDER_TOP_DOCS", 10)
        top_n = max(1, int(top_n))

        scored_docs: List[Tuple[str, float]] = []

        for doc_id in ids:
            try:
                vs = self.vector_store.load_vectorstore(self.chat_id, doc_id)
                # solo 1 candidato para rankear el documento
                pairs = self._safe_similarity_search_with_score(vs, query, k=1)
                if not pairs:
                    continue
                _, best_score = pairs[0]
                scored_docs.append((doc_id, float(best_score)))
            except Exception:
                continue

        # si algo salió mal, no mates la query: usa todos
        if not scored_docs:
            return ids[:top_n]

        scored_docs.sort(key=lambda x: x[1])
        return [d for d, _ in scored_docs[:top_n]]

    # -----------------------------
    # 2) Recuperación multi-doc
    # -----------------------------
    def get_relevant_documents(self, query: str) -> List[Document]:
        ids = [d for d in (self.doc_ids or []) if d]
        if not ids:
            return []

        # ✅ Paso A: elegir docs candidatos primero
        candidate_doc_ids = self._select_top_docs(query, ids)

        # ✅ Paso B: por cada doc candidato, traer chunks
        per_doc_k = max(4, int(self.per_doc_k))
        fetch_k = max(per_doc_k, per_doc_k * max(1, int(self.fetch_k_multiplier)))

        scored: List[Tuple[Document, float]] = []
        seen_keys = set()

        for doc_id in candidate_doc_ids:
            try:
                vs = self.vector_store.load_vectorstore(self.chat_id, doc_id)
            except Exception:
                continue

            if self.use_mmr:
                docs = self._safe_mmr(vs, query, k=per_doc_k, fetch_k=fetch_k)
                # MMR no siempre da score, entonces asigno score incremental
                for rank, d in enumerate(docs):
                    d.metadata = d.metadata or {}
                    d.metadata.setdefault("chat_session_id", self.chat_id)
                    d.metadata.setdefault("document_id", doc_id)

                    key = (
                        d.metadata.get("filename"),
                        d.metadata.get("page"),
                        d.metadata.get("chunk_index"),
                        doc_id,
                    )
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)

                    # score artificial: preserva orden MMR
                    scored.append((d, float(rank)))
            else:
                pairs = self._safe_similarity_search_with_score(vs, query, k=fetch_k)
                # toma top per_doc_k por doc para no inundar
                pairs = pairs[:per_doc_k]

                for d, score in pairs:
                    d.metadata = d.metadata or {}
                    d.metadata.setdefault("chat_session_id", self.chat_id)
                    d.metadata.setdefault("document_id", doc_id)

                    key = (
                        d.metadata.get("filename"),
                        d.metadata.get("page"),
                        d.metadata.get("chunk_index"),
                        doc_id,
                    )
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)

                    scored.append((d, float(score) if score is not None else 0.0))

        if not scored:
            return []

        # ✅ Paso C: top-k global
        scored.sort(key=lambda x: x[1])
        return [d for d, _ in scored[: int(self.k)]]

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

        if not file.filename or not file.filename.lower().endswith('.pdf'):
            raise ValueError("Only PDF files are supported")

        filename = re.sub(r'[^a-zA-Z0-9\._-]', '_', file.filename)

        if not doc_id:
            doc_id = f"doc_{uuid.uuid4().hex[:16]}"

        session_pdf_dir = self._get_session_pdf_dir(chat_id)
        pdf_path = session_pdf_dir / f"{doc_id}_{filename}"

        try:
            pdf_path.parent.mkdir(parents=True, exist_ok=True)

            with open(pdf_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)

            doc_id, chunks = self.processor.process_pdf(
                pdf_path=pdf_path,
                doc_id=doc_id,
                chat_session_id=chat_id
            )

            self.vector_store.create_vector_store(
                session_id=chat_id,
                doc_id=doc_id,
                chunks=chunks,
                filename=filename
            )

            self.chat_manager.attach_document_to_chat(
                chat_id=chat_id,
                doc_id=doc_id,
                filename=filename,
                chunks_created=len(chunks)
            )

            try:
                if pdf_path.exists():
                    pdf_path.unlink()
            except Exception as e:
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
            try:
                if pdf_path.exists():
                    pdf_path.unlink()
            except Exception:
                pass

            raise ValueError(f"Failed to process PDF: {str(e)}")

    # ============================================================
    # ✅ Opción B: query robusta (sin “random”) + prompt estricto
    # ============================================================
    def query_chat_documents(
        self,
        chat_id: str,
        question: str,
        doc_ids: Optional[List[str]] = None,
        k: int = 10,
    ) -> Dict[str, Any]:
        start_time = time.time()

        if not question or not question.strip():
            raise ValueError("Question cannot be empty")

        try:
            effective_doc_ids = doc_ids or self.chat_manager.get_documents_for_chat(chat_id)

            if not effective_doc_ids:
                raise FileNotFoundError(
                    "No documents have been uploaded to this chat session yet. Please upload a PDF document first."
                )

            retriever = MultiDocFAISSRetriever(
                vector_store=self.vector_store,
                chat_id=chat_id,
                doc_ids=effective_doc_ids,
                k=int(k) if k else 10,
                per_doc_k=12,
                use_mmr=True,
                fetch_k_multiplier=4,
                top_docs=getattr(settings, "FOLDER_TOP_DOCS", 10),  # ✅ clave
            )

            prompt = PromptTemplate(
                input_variables=["context", "question"],
                template=(
                    "Eres un asistente de consulta de documentos PDF.\n"
                    "Responde SOLO usando el CONTEXTO proporcionado.\n"
                    "Si la información solicitada NO aparece en el contexto, responde exactamente:\n"
                    "\"No se encontró esa información en los documentos proporcionados.\".\n"
                    "No inventes datos, no asumas, no completes con conocimiento externo.\n\n"
                    "CONTEXTO:\n{context}\n\n"
                    "PREGUNTA:\n{question}\n\n"
                    "RESPUESTA (en español):"
                ),
            )

            qa_chain = RetrievalQA.from_chain_type(
                llm=self.llm,
                chain_type="stuff",
                retriever=retriever,
                return_source_documents=True,
                chain_type_kwargs={"prompt": prompt},
            )

            result = qa_chain({"query": question})

            answer = (result.get("result") or "").strip()
            source_docs: List[Document] = result.get("source_documents") or []

            sources = sorted(list(set(
                (d.metadata or {}).get("filename", "Unknown")
                for d in source_docs
            )))

            doc_ids_used = set(
                (d.metadata or {}).get("document_id")
                for d in source_docs
                if (d.metadata or {}).get("document_id")
            )

            processing_time = time.time() - start_time

            return {
                "answer": answer,
                "sources": sources,
                "doc_count": len(doc_ids_used),
                "processing_time": processing_time,
                "session_id": chat_id,
            }

        except FileNotFoundError:
            raise
        except Exception as e:
            raise ValueError(f"Query failed: {str(e)}")

    # (resto de tus métodos: list_session_documents, delete, upload_folder, etc.)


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