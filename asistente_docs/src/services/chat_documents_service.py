# src/services/chat_documents_service.py
"""
Chat-scoped document service for session-isolated PDF QA.
Handles upload, indexing, and querying of documents within chat sessions.

OPTIMIZED VERSION:
- Parallel PDF processing
- LRU cache with TTL for vector stores
- Parallel document ranking
- Batch operations
- Better error handling
"""

import asyncio
import shutil
import time
import uuid
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

from fastapi import UploadFile, BackgroundTasks
from langchain.chains import RetrievalQA
from langchain.schema import Document

from ..core import settings, DocumentProcessor, VectorStoreManager
from ..core.chat_manager import ChatManager
from ..utils.llm import LocalAPILLM


# ============================================================
# 🚀 OPTIMIZATION: LRU Cache with TTL for vector stores
# ============================================================
class _VectorStoreCache:
    """LRU Cache with TTL to prevent unlimited memory growth"""
    
    def __init__(self, max_size: int = 100, ttl_seconds: int = 1800):
        self.max_size = max_size
        self.ttl = ttl_seconds
        self._cache: OrderedDict = OrderedDict()
        self._timestamps: Dict[str, float] = {}
    
    def get(self, key: str) -> Optional[Any]:
        if key not in self._cache:
            return None
        
        # Check expiration
        if time.time() - self._timestamps[key] > self.ttl:
            self._cache.pop(key)
            self._timestamps.pop(key)
            return None
        
        # Move to end (most recently used)
        self._cache.move_to_end(key)
        return self._cache[key]
    
    def set(self, key: str, value: Any):
        if key in self._cache:
            self._cache.move_to_end(key)
        else:
            self._cache[key] = value
            self._timestamps[key] = time.time()
            
            # Remove oldest if exceeds limit
            if len(self._cache) > self.max_size:
                oldest_key = next(iter(self._cache))
                self._cache.pop(oldest_key)
                self._timestamps.pop(oldest_key)
    
    def clear(self):
        self._cache.clear()
        self._timestamps.clear()
    
    def size(self) -> int:
        return len(self._cache)


# ============================================================
# ✅ Opción B: Retriever robusto multi-doc (2 etapas) - OPTIMIZADO
# - Etapa 1: elige top-docs candidatos por score mínimo
# - Etapa 2: busca más profundo en esos docs y arma top-k global
# - Soporta similarity_search_with_score y relevance_scores
# - NUEVO: Carga paralela de vector stores + caché inteligente
# ============================================================
try:
    from langchain_core.retrievers import BaseRetriever
except Exception:
    from langchain.schema import BaseRetriever

try:
    from langchain.prompts import PromptTemplate
except Exception:
    PromptTemplate = None


class MultiDocFAISSRetriever(BaseRetriever):
    """
    Retriever Opción B (robusto) - OPTIMIZADO:
    - Abre el índice FAISS de cada doc_id (dentro del chat)
    - Etapa 1: ranking de docs por score mínimo (top_docs) - PARALELO
    - Etapa 2: búsqueda profunda en esos docs, top-k global de chunks
    - NUEVO: Cache LRU con TTL + carga paralela
    """

    # ✅ Campos Pydantic (evita el error "object has no field ...")
    vector_store: Any
    chat_id: str
    doc_ids: List[str]
    k: int = 10
    per_doc_k: int = 12
    top_docs: int = 10
    fetch_k_multiplier: int = 4
    score_threshold: float = 1.25  # Mantener para compatibilidad
    quick_k: int = 6  # Mantener para compatibilidad

    class Config:
        arbitrary_types_allowed = True
        extra = "allow"

    def __init__(self, **data: Any):
        super().__init__(**data)
        # 🚀 NUEVO: Cache compartido optimizado
        if not hasattr(self.__class__, '_shared_cache'):
            self.__class__._shared_cache = _VectorStoreCache(
                max_size=getattr(settings, 'VECTOR_CACHE_SIZE', 100),
                ttl_seconds=getattr(settings, 'VECTOR_CACHE_TTL', 1800)
            )
        # 🚀 NUEVO: Thread pool para operaciones I/O
        if not hasattr(self.__class__, '_executor'):
            max_workers = getattr(settings, 'MAX_RETRIEVER_WORKERS', 4)
            self.__class__._executor = ThreadPoolExecutor(
                max_workers=max_workers,
                thread_name_prefix="vs_loader"
            )
        self.debug_last: Dict[str, Any] = {}  # Mantener para compatibilidad

    def _get_vs(self, doc_id: str):
        """🚀 OPTIMIZADO: Get vector store with cache"""
        cache_key = f"{self.chat_id}:{doc_id}"
        
        # Try cache first
        cached = self.__class__._shared_cache.get(cache_key)
        if cached is not None:
            return cached
        
        # Load and cache
        vs = self.vector_store.load_vectorstore(self.chat_id, doc_id)
        self.__class__._shared_cache.set(cache_key, vs)
        return vs

    def _load_vs_batch(self, doc_ids: List[str]) -> Dict[str, Any]:
        """🚀 NUEVO: Parallel loading of multiple vector stores"""
        def load_single(doc_id: str) -> Tuple[str, Any]:
            try:
                vs = self._get_vs(doc_id)
                return (doc_id, vs)
            except Exception as e:
                return (doc_id, None)
        
        # Load in parallel
        futures = [
            self.__class__._executor.submit(load_single, doc_id) 
            for doc_id in doc_ids
        ]
        
        results = {}
        for future in futures:
            try:
                doc_id, vs = future.result(timeout=30)
                if vs is not None:
                    results[doc_id] = vs
            except Exception:
                pass
        
        return results

    def _safe_similarity_search_with_score(self, vs, query: str, k: int):
        """Mantener método original para compatibilidad"""
        try:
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
        except Exception:
            return []

    def _rank_docs_by_best_hit(self, query: str, doc_ids: List[str]) -> List[str]:
        """
        🚀 OPTIMIZADO: Etapa 1 con carga paralela de vector stores
        Calcula el mejor score por doc y devuelve doc_ids ordenados.
        """
        # 🚀 Pre-cargar todos los VS en paralelo
        vs_map = self._load_vs_batch(doc_ids)
        
        if not vs_map:
            return []
        
        quick_k = max(2, int(getattr(self, "quick_k", 6)))
        
        def rank_single(doc_id: str) -> Optional[Tuple[str, float]]:
            vs = vs_map.get(doc_id)
            if not vs:
                return None
            
            hits = self._safe_similarity_search_with_score(vs, query, k=quick_k)
            if not hits:
                return None
            
            best_score = min(float(s) if s is not None else 0.0 for _, s in hits)
            return (doc_id, best_score)
        
        # 🚀 Ranking en paralelo
        futures = [
            self.__class__._executor.submit(rank_single, doc_id) 
            for doc_id in vs_map.keys()
        ]
        
        best_per_doc = []
        for future in futures:
            try:
                result = future.result(timeout=15)
                if result:
                    best_per_doc.append(result)
            except Exception:
                pass
        
        best_per_doc.sort(key=lambda x: x[1])  # menor = mejor
        return [doc_id for doc_id, _ in best_per_doc]

    def get_relevant_documents(self, query: str) -> List[Document]:
        """Mantener firma exacta del método original"""
        ids = [d for d in (self.doc_ids or []) if d]
        if not ids:
            self.debug_last = {"reason": "no_doc_ids"}
            return []

        # ---------
        # Etapa 1: si hay muchos docs, filtra candidatos (top_docs)
        # ---------
        ordered = self._rank_docs_by_best_hit(query, ids)
        if not ordered:
            self.debug_last = {"reason": "no_rank_hits"}
            return []

        top_docs_count = int(self.top_docs) if self.top_docs else min(10, len(ordered))
        candidate_doc_ids = ordered[: min(top_docs_count, len(ordered))]

        # 🚀 NUEVO: Aplicar threshold si está configurado
        threshold = float(getattr(self, "score_threshold", 1.25))
        if threshold > 0:
            # Necesitamos los scores, re-hacemos la búsqueda rápida
            scored_candidates = []
            for doc_id in candidate_doc_ids:
                try:
                    vs = self._get_vs(doc_id)
                    hits = self._safe_similarity_search_with_score(vs, query, k=2)
                    if hits:
                        best = min(float(s) if s is not None else 0.0 for _, s in hits)
                        if best <= threshold:
                            scored_candidates.append(doc_id)
                except Exception:
                    pass
            
            if scored_candidates:
                candidate_doc_ids = scored_candidates

        # ---------
        # Etapa 2: búsqueda profunda en docs candidatos
        # ---------
        per_doc = int(self.per_doc_k) if self.per_doc_k else 12
        per_doc = max(4, min(per_doc, 30))

        # fetch_k real para tener "competencia" (reduce random)
        fetch_k = per_doc * max(1, int(self.fetch_k_multiplier))

        # 🚀 Pre-cargar VS de candidatos
        vs_map = self._load_vs_batch(candidate_doc_ids)
        
        scored: List[Tuple[Document, float]] = []
        per_doc_counts: Dict[str, int] = {}  # Mantener para debug_last

        for doc_id in candidate_doc_ids:
            vs = vs_map.get(doc_id)
            if not vs:
                continue

            hits = self._safe_similarity_search_with_score(vs, query, k=fetch_k)
            
            # 🚀 OPTIMIZADO: Obtener metadata una sola vez por documento
            try:
                doc_meta = self.vector_store.get_document_metadata(self.chat_id, doc_id) or {}
            except Exception:
                doc_meta = {}
            
            filename = doc_meta.get("filename", "Unknown")

            for d, score in hits:
                # metadata mínima consistente
                if not getattr(d, "metadata", None):
                    d.metadata = {}
                d.metadata.setdefault("chat_session_id", self.chat_id)
                d.metadata.setdefault("document_id", doc_id)
                d.metadata.setdefault("filename", filename)
                d.metadata.setdefault("source", filename)
                scored.append((d, float(score) if score is not None else 0.0))
                per_doc_counts[doc_id] = per_doc_counts.get(doc_id, 0) + 1

        if not scored:
            self.debug_last = {
                "reason": "no_scored_hits",
                "candidate_doc_ids": candidate_doc_ids,
            }
            return []

        # menor score = mejor
        scored.sort(key=lambda x: x[1])

        # Top-k global final (no más de FOLDER_TOP_CHUNKS)
        final_k = int(self.k) if self.k else 10
        final_k = max(4, min(final_k, getattr(settings, "FOLDER_TOP_CHUNKS", 20)))

        # Mantener debug_last para compatibilidad
        self.debug_last = {
            "candidate_doc_ids": candidate_doc_ids,
            "fetch_k": fetch_k,
            "final_k": final_k,
            "per_doc_counts": per_doc_counts,
            "cache_size": self.__class__._shared_cache.size(),
        }

        return [d for d, _ in scored[:final_k]]

    async def aget_relevant_documents(self, query: str) -> List[Document]:
        """Mantener firma exacta del método original"""
        return self.get_relevant_documents(query)

    def _get_relevant_documents(self, query: str) -> List[Document]:
        """Mantener para compatibilidad con LangChain"""
        return self.get_relevant_documents(query)

    async def _aget_relevant_documents(self, query: str) -> List[Document]:
        """Mantener para compatibilidad con LangChain"""
        return await self.aget_relevant_documents(query)


# ============================================================
# 🚀 OPTIMIZED: Helper for parallel PDF processing
# ============================================================
async def _process_single_pdf_task(
    file: UploadFile,
    chat_id: str,
    processor: DocumentProcessor,
    vector_store: VectorStoreManager,
    chat_manager: ChatManager,
    session_pdf_dir: Path,
    doc_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Process a single PDF in isolation for parallel execution"""
    start_time = time.time()
    
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise ValueError(f"Only PDF files are supported: {file.filename}")
    
    filename = re.sub(r"[^a-zA-Z0-9\._-]", "_", file.filename)
    
    if not doc_id:
        doc_id = f"doc_{uuid.uuid4().hex[:16]}"
    
    pdf_path = session_pdf_dir / f"{doc_id}_{filename}"
    
    try:
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Save file
        with open(pdf_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Process PDF -> chunks
        doc_id, chunks = processor.process_pdf(
            pdf_path=pdf_path,
            doc_id=doc_id,
            chat_session_id=chat_id,
        )
        
        # Create vector store
        vector_store.create_vector_store(
            session_id=chat_id,
            doc_id=doc_id,
            chunks=chunks,
            filename=filename,
        )
        
        # Attach to chat
        chat_manager.attach_document_to_chat(
            chat_id=chat_id,
            doc_id=doc_id,
            filename=filename,
            chunks_created=len(chunks),
        )
        
        # Clean up PDF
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
            "error": None,
        }
    
    except Exception as e:
        try:
            if pdf_path.exists():
                pdf_path.unlink()
        except Exception:
            pass
        
        return {
            "status": "failed",
            "document_id": doc_id,
            "filename": filename,
            "chunks_created": 0,
            "processing_time": time.time() - start_time,
            "error": str(e),
        }


class ChatDocumentsService:
    """
    Service for managing chat-session-scoped document operations.
    
    OPTIMIZED VERSION with:
    - Parallel PDF processing
    - Vector store caching
    - Better error handling
    - Performance metrics
    """

    def __init__(self):
        self.processor = DocumentProcessor()
        self.vector_store = VectorStoreManager()
        self.chat_manager = ChatManager()
        self.llm = LocalAPILLM()

        self.upload_base = settings.UPLOAD_DIR
        self.upload_base.mkdir(parents=True, exist_ok=True)

    def _get_session_pdf_dir(self, chat_id: str) -> Path:
        """Mantener método exacto del original"""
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
        Mantener firma exacta del método original
        🚀 OPTIMIZADO: Mejor manejo de errores
        """
        session_pdf_dir = self._get_session_pdf_dir(chat_id)
        
        result = await _process_single_pdf_task(
            file=file,
            chat_id=chat_id,
            processor=self.processor,
            vector_store=self.vector_store,
            chat_manager=self.chat_manager,
            session_pdf_dir=session_pdf_dir,
            doc_id=doc_id,
        )
        
        if result["error"]:
            raise ValueError(f"Failed to process PDF: {result['error']}")
        
        # Mantener formato de respuesta original
        return {
            "status": "success",
            "document_id": result["document_id"],
            "filename": result["filename"],
            "chunks_created": result["chunks_created"],
            "processing_time": result["processing_time"],
            "message": (
                f"Document '{result['filename']}' successfully processed: "
                f"PDF → Text → {result['chunks_created']} Chunks → Embeddings → Vector DB (FAISS)"
            ),
        }

    def query_chat_documents(
        self,
        chat_id: str,
        question: str,
        doc_ids: Optional[List[str]] = None,
        k: int = 20,
    ) -> Dict[str, Any]:
        """
        Mantener firma exacta del método original
        🚀 OPTIMIZADO: Usa retriever con cache y carga paralela
        """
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

            # 🚀 OPTIMIZADO: Retriever con cache y carga paralela
            retriever = MultiDocFAISSRetriever(
                vector_store=self.vector_store,
                chat_id=chat_id,
                doc_ids=effective_doc_ids,
                k=min(int(k) if k else 20, top_chunks),
                per_doc_k=16,
                top_docs=top_docs,
                fetch_k_multiplier=3,
                score_threshold=1.25,
                quick_k=6,
            )

            chain_kwargs = {}
            if PromptTemplate is not None:
                # Mantener prompt original exacto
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

            # Mantener formato de respuesta original exacto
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
        """Mantener método exacto del original"""
        doc_ids = self.chat_manager.get_documents_for_chat(chat_id)

        documents = []
        for doc_id in doc_ids:
            metadata = self.vector_store.get_document_metadata(chat_id, doc_id)
            if metadata:
                documents.append(metadata)

        return documents

    def get_chat_documents(self, chat_id: str) -> List[Dict[str, Any]]:
        """Mantener método exacto del original"""
        return self.list_session_documents(chat_id)

    def delete_session_document(self, chat_id: str, doc_id: str) -> bool:
        """Mantener método exacto del original"""
        self.vector_store.delete_vector_store(chat_id, doc_id)
        return True

    async def delete_chat_document(self, chat_id: str, doc_id: str) -> bool:
        """Mantener método exacto del original"""
        return self.delete_session_document(chat_id, doc_id)

    async def index_chat_documents(self, chat_id: str, background_tasks: BackgroundTasks) -> Dict[str, Any]:
        """Mantener método exacto del original"""
        return {"status": "success", "message": "Indexing completed (placeholder)"}

    async def upload_and_index_folder(self, chat_id: str, files: List[UploadFile]) -> Dict[str, Any]:
        """
        Mantener firma exacta del método original
        🚀 OPTIMIZADO: Procesamiento paralelo de PDFs con semáforo
        """
        session_pdf_dir = self._get_session_pdf_dir(chat_id)
        
        # 🚀 Configurar límite de concurrencia
        max_workers = getattr(settings, 'MAX_PDF_WORKERS', 3)
        semaphore = asyncio.Semaphore(max_workers)
        
        async def process_with_limit(file: UploadFile):
            async with semaphore:
                return await _process_single_pdf_task(
                    file=file,
                    chat_id=chat_id,
                    processor=self.processor,
                    vector_store=self.vector_store,
                    chat_manager=self.chat_manager,
                    session_pdf_dir=session_pdf_dir,
                )
        
        # 🚀 Process all PDFs in parallel (with semaphore limit)
        results_list = await asyncio.gather(
            *[process_with_limit(file) for file in files],
            return_exceptions=True
        )
        
        # Compile results - mantener formato original exacto
        results = {
            "total_files": len(files),
            "successful": 0,
            "failed": 0,
            "documents": []
        }
        
        for result in results_list:
            if isinstance(result, Exception):
                results["failed"] += 1
                print(f"Failed to index file: {result}")
            elif result.get("error"):
                results["failed"] += 1
                print(f"Failed to index {result.get('filename', 'unknown')}: {result['error']}")
            else:
                results["successful"] += 1
                results["documents"].append({
                    "id": result["document_id"],
                    "filename": result["filename"]
                })
        
        return results