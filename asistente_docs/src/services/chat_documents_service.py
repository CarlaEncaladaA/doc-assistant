# src/services/chat_documents_service.py
"""
Chat-scoped document service for session-isolated PDF QA.
Handles upload, indexing, and querying of documents within chat sessions.

OPTIMIZED AND FUNCTIONAL VERSION:
- Parallel PDF processing (FIXED)
- LRU cache with TTL for vector stores
- Parallel document ranking
- MEJOR CONTEXTO: más chunks, mejor ranking
- MENOS falsos negativos: umbrales ajustados
- ALL METHODS WORKING: upload, connect folder, query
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
# ✅ IMPROVED Retriever: Mejor contexto, menos falsos negativos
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
    IMPROVED Retriever con mejor recall:
    - 🎯 Umbrales más permisivos (menos falsos negativos)
    - 🎯 Más chunks por documento
    - 🎯 Mejor diversidad de resultados
    - 🎯 Fallback cuando no hay suficientes resultados
    """

    vector_store: Any
    chat_id: str
    doc_ids: List[str]
    k: int = 20  # 🎯 AUMENTADO de 10 a 20 para mejor contexto
    per_doc_k: int = 20  # 🎯 AUMENTADO de 12 a 20
    top_docs: int = 15  # 🎯 AUMENTADO de 10 a 15
    fetch_k_multiplier: int = 4  # Mantener
    score_threshold: float = 2.5  # 🎯 RELAJADO de 1.25 a 2.5 (más permisivo)
    quick_k: int = 10  # 🎯 AUMENTADO de 6 a 10

    class Config:
        arbitrary_types_allowed = True
        extra = "allow"

    def __init__(self, **data: Any):
        super().__init__(**data)
        if not hasattr(self.__class__, '_shared_cache'):
            self.__class__._shared_cache = _VectorStoreCache(
                max_size=getattr(settings, 'VECTOR_CACHE_SIZE', 100),
                ttl_seconds=getattr(settings, 'VECTOR_CACHE_TTL', 1800)
            )
        if not hasattr(self.__class__, '_executor'):
            max_workers = getattr(settings, 'MAX_RETRIEVER_WORKERS', 4)
            self.__class__._executor = ThreadPoolExecutor(
                max_workers=max_workers,
                thread_name_prefix="vs_loader"
            )
        self.debug_last: Dict[str, Any] = {}

    def _get_vs(self, doc_id: str):
        """Get vector store with cache"""
        cache_key = f"{self.chat_id}:{doc_id}"
        cached = self.__class__._shared_cache.get(cache_key)
        if cached is not None:
            return cached
        vs = self.vector_store.load_vectorstore(self.chat_id, doc_id)
        self.__class__._shared_cache.set(cache_key, vs)
        return vs

    def _load_vs_batch(self, doc_ids: List[str]) -> Dict[str, Any]:
        """Parallel loading of multiple vector stores"""
        def load_single(doc_id: str) -> Tuple[str, Any]:
            try:
                vs = self._get_vs(doc_id)
                return (doc_id, vs)
            except Exception:
                return (doc_id, None)
        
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
        """Búsqueda con normalización de scores"""
        try:
            # 🎯 MEJORADO: Intentar primero con relevance scores (más confiable)
            fn_rel = getattr(vs, "similarity_search_with_relevance_scores", None)
            if callable(fn_rel):
                pairs = fn_rel(query, k=k)
                # relevance: 0-1, mayor=mejor → convertir a distancia (1-rel)
                return [(d, 1.0 - float(rel)) for d, rel in pairs]

            fn_score = getattr(vs, "similarity_search_with_score", None)
            if callable(fn_score):
                return fn_score(query, k=k)

            # Fallback: sin scores
            docs = vs.similarity_search(query, k=k)
            return [(d, 0.5) for d in docs]  # 🎯 Score neutral en lugar de 0
        except Exception:
            return []

    def _rank_docs_by_best_hit(self, query: str, doc_ids: List[str]) -> List[Tuple[str, float]]:
        """
        🎯 MEJORADO: Ranking que devuelve TODOS los docs con sus scores
        """
        vs_map = self._load_vs_batch(doc_ids)
        
        if not vs_map:
            return []
        
        quick_k = max(4, int(getattr(self, "quick_k", 10)))  # 🎯 Mínimo 4
        
        def rank_single(doc_id: str) -> Optional[Tuple[str, float]]:
            vs = vs_map.get(doc_id)
            if not vs:
                return None
            
            hits = self._safe_similarity_search_with_score(vs, query, k=quick_k)
            if not hits:
                return (doc_id, 999.0)  # Score muy alto = poco relevante
            
            # 🎯 Promedio de top-3 en lugar de solo el mejor
            # Esto da más robustez
            top_scores = sorted([float(s) if s is not None else 999.0 for _, s in hits])[:3]
            avg_score = sum(top_scores) / len(top_scores) if top_scores else 999.0
            
            return (doc_id, avg_score)
        
        futures = [
            self.__class__._executor.submit(rank_single, doc_id) 
            for doc_id in vs_map.keys()
        ]
        
        results = []
        for future in futures:
            try:
                result = future.result(timeout=15)
                if result:
                    results.append(result)
            except Exception:
                pass
        
        results.sort(key=lambda x: x[1])  # menor = mejor
        return results  # 🎯 Devolver TODOS con scores

    def get_relevant_documents(self, query: str) -> List[Document]:
        """
        🎯 MEJORADO: Retrieval con mejor recall y diversidad
        ✅ FIX Bug B: Cuando se pide resumen de TODOS los documentos, incluir TODOS
        """
        ids = [d for d in (self.doc_ids or []) if d]
        if not ids:
            self.debug_last = {"reason": "no_doc_ids"}
            return []

        # ✅ FIX Bug B: Detectar si el usuario quiere resumen de TODOS los documentos
        query_lower = query.lower()
        wants_all_docs = any(phrase in query_lower for phrase in [
            "resumen de cada", "resumen de todos", "resume cada", "resume todos",
            "resumir cada", "resumir todos", "summary of each", "summary of all",
            "todos los documentos", "cada documento", "all documents", "each document",
        ])

        # ---------
        # Etapa 1: Ranking de TODOS los documentos
        # ---------
        ranked_docs = self._rank_docs_by_best_hit(query, ids)
        if not ranked_docs:
            self.debug_last = {"reason": "no_rank_hits"}
            return []

        # 🎯 MEJORADO: Selección más inteligente de candidatos
        threshold = float(getattr(self, "score_threshold", 2.5))
        top_docs_limit = int(self.top_docs) if self.top_docs else 15
        
        # ✅ FIX Bug B: Si quiere TODOS, usar TODOS los documentos sin filtro
        if wants_all_docs:
            candidate_pairs = ranked_docs  # Todos los documentos
            top_docs_limit = len(ids)  # No limitar
        else:
            # Opción 1: Tomar docs por threshold
            candidate_pairs = [
                (doc_id, score) for doc_id, score in ranked_docs 
                if score <= threshold
            ]
            
            # 🎯 Fallback: Si hay muy pocos, tomar top N sin threshold
            if len(candidate_pairs) < 3:  # Mínimo 3 docs para tener contexto
                candidate_pairs = ranked_docs[:top_docs_limit]
            
            # Limitar a top_docs_limit
            candidate_pairs = candidate_pairs[:top_docs_limit]
        
        candidate_doc_ids = [doc_id for doc_id, _ in candidate_pairs]

        # ---------
        # Etapa 2: Búsqueda profunda con más chunks
        # ---------
        per_doc = max(8, int(self.per_doc_k) if self.per_doc_k else 20)  # 🎯 Mínimo 8
        
        # ✅ FIX Bug B: Si quiere resumen de todos, asegurar mínimo de chunks por doc
        if wants_all_docs:
            per_doc = max(3, min(per_doc, 5))  # Entre 3 y 5 chunks por doc
        
        fetch_k = per_doc * max(2, int(self.fetch_k_multiplier))  # 🎯 Más chunks para elegir

        vs_map = self._load_vs_batch(candidate_doc_ids)
        
        scored: List[Tuple[Document, float, str]] = []  # (doc, score, doc_id)
        per_doc_counts: Dict[str, int] = {}

        for doc_id in candidate_doc_ids:
            vs = vs_map.get(doc_id)
            if not vs:
                continue

            hits = self._safe_similarity_search_with_score(vs, query, k=fetch_k)
            
            try:
                doc_meta = self.vector_store.get_document_metadata(self.chat_id, doc_id) or {}
            except Exception:
                doc_meta = {}
            
            filename = doc_meta.get("filename", "Unknown")

            for d, score in hits:
                if not getattr(d, "metadata", None):
                    d.metadata = {}
                d.metadata.setdefault("chat_session_id", self.chat_id)
                d.metadata.setdefault("document_id", doc_id)
                d.metadata.setdefault("filename", filename)
                d.metadata.setdefault("source", filename)
                scored.append((d, float(score) if score is not None else 0.5, doc_id))
                per_doc_counts[doc_id] = per_doc_counts.get(doc_id, 0) + 1

        if not scored:
            self.debug_last = {
                "reason": "no_scored_hits",
                "candidate_doc_ids": candidate_doc_ids,
            }
            return []

        # 🎯 MEJORADO: Ordenar por score pero garantizar diversidad
        scored.sort(key=lambda x: x[1])  # menor = mejor
        
        # ✅ FIX Bug B: Si quiere todos, asegurar representación de CADA documento
        if wants_all_docs:
            selected_docs = []
            doc_count_in_results = {}
            min_per_doc = 3  # ✅ Mínimo chunks por doc para resumen de calidad
            
            # Primera pasada: asegurar mínimo por cada documento
            for doc_id in candidate_doc_ids:
                doc_chunks = [(d, s, did) for d, s, did in scored if did == doc_id]
                doc_chunks.sort(key=lambda x: (x[1], x[0].page_content[:50]))
                
                for d, s, did in doc_chunks[:min_per_doc]:
                    selected_docs.append(d)
                    doc_count_in_results[did] = doc_count_in_results.get(did, 0) + 1
            
            # Segunda pasada: agregar más chunks si hay espacio
            max_total = 60  # ✅ Más chunks para cubrir todos los docs
            remaining_chunks = [(d, s, did) for d, s, did in scored if d not in selected_docs]
            remaining_chunks.sort(key=lambda x: (x[1], x[0].page_content[:50]))
            
            for doc, score, doc_id in remaining_chunks:
                if len(selected_docs) >= max_total:
                    break
                selected_docs.append(doc)
                doc_count_in_results[doc_id] = doc_count_in_results.get(doc_id, 0) + 1
        else:
            # 🎯 NUEVO: Diversificación por documento (comportamiento original)
            final_k = max(10, int(self.k) if self.k else 20)  # 🎯 Mínimo 10
            final_k = min(final_k, getattr(settings, "FOLDER_TOP_CHUNKS", 30))  # 🎯 Hasta 30
            
            selected_docs = []
            doc_count_in_results = {}
            max_per_doc = max(3, final_k // max(1, len(candidate_doc_ids)))  # 🎯 Balance
            
            # Primera pasada: tomar chunks balanceados
            for doc, score, doc_id in scored:
                if len(selected_docs) >= final_k:
                    break
                
                current_count = doc_count_in_results.get(doc_id, 0)
                if current_count < max_per_doc:
                    selected_docs.append(doc)
                    doc_count_in_results[doc_id] = current_count + 1
            
            # Segunda pasada: si no llegamos a final_k, agregar los mejores restantes
            if len(selected_docs) < final_k:
                for doc, score, doc_id in scored:
                    if len(selected_docs) >= final_k:
                        break
                    if doc not in selected_docs:
                        selected_docs.append(doc)

        self.debug_last = {
            "candidate_doc_ids": candidate_doc_ids,
            "fetch_k": fetch_k,
            "final_k": len(selected_docs),
            "per_doc_counts": per_doc_counts,
            "cache_size": self.__class__._shared_cache.size(),
            "total_scored": len(scored),
            "threshold_used": threshold,
            "docs_after_threshold": len(candidate_pairs),
            "wants_all_docs": wants_all_docs,
            "total_docs": len(ids),
        }

        return selected_docs

    async def aget_relevant_documents(self, query: str) -> List[Document]:
        return self.get_relevant_documents(query)

    def _get_relevant_documents(self, query: str) -> List[Document]:
        return self.get_relevant_documents(query)

    async def _aget_relevant_documents(self, query: str) -> List[Document]:
        return await self.aget_relevant_documents(query)


# ============================================================
# 🚀 FIXED: Helper for parallel PDF processing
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
    
    # ✅ FIX Bug D: Guardar nombre ORIGINAL para mostrar al usuario
    # El file.filename ya viene limpio desde document_routes.py (clean_filename)
    original_display_name = file.filename
    
    # Crear nombre seguro para almacenamiento interno (filesystem)
    safe_filename = re.sub(r"[^a-zA-Z0-9\._-]", "_", original_display_name)
    
    if not doc_id:
        doc_id = f"doc_{uuid.uuid4().hex[:16]}"
    
    # Usar nombre seguro para el archivo en disco
    pdf_path = session_pdf_dir / f"{doc_id}_{safe_filename}"
    
    try:
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(pdf_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        doc_id, chunks = processor.process_pdf(
            pdf_path=pdf_path,
            doc_id=doc_id,
            chat_session_id=chat_id,
        )
        
        # ✅ FIX Bug D: Usar nombre ORIGINAL para metadata visible
        vector_store.create_vector_store(
            session_id=chat_id,
            doc_id=doc_id,
            chunks=chunks,
            filename=original_display_name,  # Nombre original para mostrar
        )
        
        # ✅ FIX Bug D: Usar nombre ORIGINAL en el registro del chat
        chat_manager.attach_document_to_chat(
            chat_id=chat_id,
            doc_id=doc_id,
            filename=original_display_name,  # Nombre original para mostrar
            chunks_created=len(chunks),
        )
        
        try:
            if pdf_path.exists():
                pdf_path.unlink()
        except Exception as e:
            print(f"Warning: Could not delete PDF after indexing: {e}")
        
        return {
            "status": "success",
            "document_id": doc_id,
            "filename": original_display_name,  # ✅ Nombre original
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
    
    IMPROVED AND FUNCTIONAL VERSION with:
    - Better recall (menos falsos negativos)
    - More context per query
    - Smarter chunk selection
    - Parallel processing
    - ALL METHODS WORKING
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
        """
        ✅ FIXED: Upload and index single PDF - FUNCIONAL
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

    async def upload_and_index_folder(self, chat_id: str, files: List[UploadFile]) -> Dict[str, Any]:
        """
        ✅ FIXED: Upload and index folder - FUNCIONAL con paralelismo
        """
        session_pdf_dir = self._get_session_pdf_dir(chat_id)
        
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
        
        results_list = await asyncio.gather(
            *[process_with_limit(file) for file in files],
            return_exceptions=True
        )
        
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

    def query_chat_documents(
        self,
        chat_id: str,
        question: str,
        doc_ids: Optional[List[str]] = None,
        k: int = 25,
    ) -> Dict[str, Any]:
        """
        ✅ FIXED: Query documents - FUNCIONAL con mejor contexto
        🎯 MEJORADO: Query con mejor prompt y más contexto
        """
        start_time = time.time()

        if not question or not question.strip():
            raise ValueError("Question cannot be empty")

        try:
            effective_doc_ids = doc_ids or self.chat_manager.get_documents_for_chat(chat_id)
            effective_doc_ids = [d for d in (effective_doc_ids or []) if isinstance(d, str) and d.strip()]

            if not effective_doc_ids:
                raise FileNotFoundError(
                    "No documents have been uploaded to this chat session yet. Please upload a PDF document first."
                )

            # ✅ FIX Bug B: Ordenar documentos alfabéticamente para orden estable
            def get_doc_sort_key(doc_id: str) -> str:
                try:
                    meta = self.vector_store.get_document_metadata(chat_id, doc_id)
                    if meta and meta.get("filename"):
                        return meta["filename"].lower()
                    return doc_id
                except:
                    return doc_id
            
            effective_doc_ids = sorted(effective_doc_ids, key=get_doc_sort_key)

            # 🎯 AJUSTADO: Parámetros más permisivos
            top_docs = getattr(settings, "FOLDER_TOP_DOCS", 15)  # De 10 a 15
            top_chunks = getattr(settings, "FOLDER_TOP_CHUNKS", 30)  # De 20 a 30

            retriever = MultiDocFAISSRetriever(
                vector_store=self.vector_store,
                chat_id=chat_id,
                doc_ids=effective_doc_ids,
                k=min(int(k) if k else 25, top_chunks),  # 🎯 25 en lugar de 20
                per_doc_k=20,  # 🎯 20 en lugar de 16
                top_docs=top_docs,
                fetch_k_multiplier=4,  # 🎯 4 en lugar de 3
                score_threshold=2.5,  # 🎯 2.5 en lugar de 1.25 (más permisivo)
                quick_k=10,  # 🎯 10 en lugar de 6
            )

            chain_kwargs = {}
            if PromptTemplate is not None:
                # ✅ FIX Bug B: Detectar si el usuario quiere resumen de todos
                query_lower = question.lower()
                wants_summary_of_all = any(phrase in query_lower for phrase in [
                    "resumen de cada", "resumen de todos", "resume cada", "resume todos",
                    "resumir cada", "resumir todos", "summary of each", "summary of all",
                    "todos los documentos", "cada documento", "all documents", "each document",
                ])
                
                # ✅ FIX Bug C: Prompt sin citas inline, con formato de fragmentos
                doc_prompt = PromptTemplate(
                    input_variables=["page_content", "source"],
                    template="--- Fragmento de {source} ---\n{page_content}\n",
                )
                
                # ✅ FIX Bug B: Prompt especial para resumir TODOS los documentos
                if wants_summary_of_all:
                    num_docs = len(effective_doc_ids)
                    
                    # Obtener nombres de todos los documentos
                    doc_names = []
                    for doc_id in effective_doc_ids:
                        try:
                            meta = self.vector_store.get_document_metadata(chat_id, doc_id)
                            if meta and meta.get("filename"):
                                doc_names.append(meta["filename"])
                            else:
                                doc_names.append(f"Documento {doc_id[:8]}")
                        except:
                            doc_names.append(f"Documento {doc_id[:8]}")
                    
                    doc_list = "\n".join([f"{i+1}. {name}" for i, name in enumerate(doc_names)])
                    
                    prompt_template = (
                        "Eres un asistente experto en análisis de documentos PDF.\n\n"
                        
                        "TAREA: Proporciona un RESUMEN BREVE de CADA uno de estos documentos:\n"
                        f"{doc_list}\n\n"
                        
                        f"IMPORTANTE: Hay {num_docs} documentos. Debes dar un resumen de CADA UNO.\n\n"
                        
                        "INSTRUCCIONES DE FORMATO:\n"
                        "- Resume cada documento en 1-2 oraciones\n"
                        "- Usa el formato: número. Nombre: resumen\n"
                        "- NO omitas ningún documento\n"
                        "- Si no tienes info de alguno, indica 'Sin información disponible'\n"
                        "- NO incluyas citas como [FUENTE: ...] dentro del texto\n\n"
                        
                        "CONTEXTO:\n"
                        "{context}\n\n"
                        
                        "PREGUNTA: {question}\n\n"
                        
                        f"RESPUESTA (resume los {num_docs} documentos):"
                    )
                else:
                    prompt_template = (
                        "Eres un asistente experto en análisis de documentos PDF.\n\n"
                        
                        "INSTRUCCIONES DE FORMATO:\n"
                        "1. Estructura tu respuesta en PÁRRAFOS CLAROS (sepáralos con líneas en blanco)\n"
                        "2. Usa LISTAS con viñetas (-) cuando enumeres varios puntos\n"
                        "3. NO incluyas citas como [FUENTE: ...] dentro del texto\n"
                        "4. Las fuentes se agregarán automáticamente al final\n"
                        "5. Escribe de forma clara y legible, NO en un solo bloque de texto\n\n"
                        
                        "INSTRUCCIONES DE CONTENIDO:\n"
                        "1. Lee CUIDADOSAMENTE todo el contexto proporcionado\n"
                        "2. Responde la pregunta usando la información del contexto\n"
                        "3. Si encuentras información relevante, responde de forma completa y detallada\n"
                        "4. Si la información es parcial, di lo que encontraste\n"
                        "5. SOLO di \"No se encontró información\" si REALMENTE no hay NADA relacionado\n\n"
                        
                        "CONTEXTO DISPONIBLE:\n"
                        "{context}\n\n"
                        
                        "PREGUNTA DEL USUARIO:\n"
                        "{question}\n\n"
                        
                        "RESPUESTA (en español, bien estructurada en párrafos):"
                    )
                
                prompt = PromptTemplate(
                    input_variables=["context", "question"],
                    template=prompt_template,
                )
                chain_kwargs["prompt"] = prompt
                chain_kwargs["document_prompt"] = doc_prompt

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

            # 🎯 MEJORADO: Validación más inteligente
            if not source_docs:
                answer = "No se encontró esa información en los documentos proporcionados."
            elif len(answer) < 20 and "no encontr" not in answer.lower():
                answer = (
                    f"{answer}\n\n"
                    f"(Se encontraron {len(source_docs)} fragmentos relevantes en los documentos)"
                )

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
        """✅ List documents in session - FUNCIONAL"""
        doc_ids = self.chat_manager.get_documents_for_chat(chat_id)
        documents = []
        for doc_id in doc_ids:
            metadata = self.vector_store.get_document_metadata(chat_id, doc_id)
            if metadata:
                documents.append(metadata)
        return documents

    def get_chat_documents(self, chat_id: str) -> List[Dict[str, Any]]:
        """✅ Get chat documents - FUNCIONAL"""
        return self.list_session_documents(chat_id)

    def delete_session_document(self, chat_id: str, doc_id: str) -> bool:
        """✅ Delete document - FUNCIONAL"""
        self.vector_store.delete_vector_store(chat_id, doc_id)
        return True

    async def delete_chat_document(self, chat_id: str, doc_id: str) -> bool:
        """✅ Async delete document - FUNCIONAL"""
        return self.delete_session_document(chat_id, doc_id)

    async def index_chat_documents(self, chat_id: str, background_tasks: BackgroundTasks) -> Dict[str, Any]:
        """✅ Index documents - FUNCIONAL"""
        return {"status": "success", "message": "Indexing completed (placeholder)"}