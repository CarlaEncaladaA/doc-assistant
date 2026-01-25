"""API route handlers for the Document Assistant."""
import json
<<<<<<< HEAD
import shutil
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
=======
from fastapi import APIRouter
>>>>>>> b90f43c (Update chat workflow)

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import StreamingResponse
from langchain.chains import RetrievalQA

from ..core import DocumentProcessor
from ..core.chat_manager import ChatManager
from ..core.config import settings
<<<<<<< HEAD
=======
from ..core.vector_store import VectorStoreManager
from ..models.schemas import (
    QueryRequest,
    QueryResponse,
    ConnectFolderRequest,
    ConnectFolderResponse,
)
from ..models.llm import LocalAPILLM
from src.utils.llm_fallback import build_answer_without_llm
from langchain.chains import RetrievalQA
from ..core.folder_connector import FolderConnector

# ⭐ FAISS GLOBAL
>>>>>>> b90f43c (Update chat workflow)
from ..core.global_faiss_manager import GlobalFaissManager
from ..core.session import session_manager
from ..core.vector_store import VectorStoreManager
from ..models import DocumentInfo, HealthResponse, UploadResponse
from ..models.llm import LocalAPILLM
from ..models.schemas import QueryRequest, QueryResponse
from ..services.documents_service import DocumentsService
from src.utils.llm_fallback import build_answer_without_llm


router = APIRouter()
document_processor = DocumentProcessor()
vector_store_manager = VectorStoreManager()
llm = LocalAPILLM()
chat_manager = ChatManager()
folder_connector = FolderConnector()
documents_service = DocumentsService()
global_faiss = GlobalFaissManager()

# Estado en memoria por sesión (no rompe compatibilidad)
DOC_STATUS: Dict[str, Dict[str, Dict[str, Any]]] = {}


def _resolve_session(request: Request, response: Response) -> str:
    return session_manager.resolve(request, response)


def _status_bucket(session_id: str) -> Dict[str, Dict[str, Any]]:
    return DOC_STATUS.setdefault(session_id, {})


@router.get("/")
async def root():
    return {"message": "Asistente de Documentos API funcionando ✅"}


# ============================================================
# DOCUMENTS
# ============================================================
@router.post("/upload", response_model=UploadResponse)
async def upload_document(request: Request, response: Response, file: UploadFile = File(...)):
    session_id = _resolve_session(request, response)

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    temp_path = settings.UPLOAD_DIR / f"temp_{uuid.uuid4()}.pdf"
    try:
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        doc_id, processed_docs = document_processor.process_pdf(temp_path)
        vector_store_manager.create_vector_store(session_id, doc_id, processed_docs, file.filename)

        final_path = settings.UPLOAD_DIR / f"{doc_id}.pdf"
        if final_path.exists():
            final_path.unlink()
        temp_path.rename(final_path)

        return UploadResponse(
            message="Documento procesado exitosamente",
            document_id=doc_id,
            filename=file.filename,
            chunks_created=len(processed_docs),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if temp_path.exists():
            temp_path.unlink()


@router.get("/documents", response_model=List[DocumentInfo])
async def list_documents(request: Request, response: Response):
    session_id = _resolve_session(request, response)
    docs = vector_store_manager.list_documents(session_id)
    return [DocumentInfo(**d) for d in docs]


<<<<<<< HEAD
=======
# ============================================================
# 🆕 CONNECT LOCAL FOLDER OF PDFs ENDPOINT
# ============================================================
@router.post("/documents/connect-folder", response_model=ConnectFolderResponse)
async def connect_folder(request: ConnectFolderRequest):
    """
    Connect a local folder of PDFs to a chat.
    
    Securely resolves folder paths within PDF_ROOT_DIR.
    Uses file hashing for deduplication to avoid re-indexing.
    Associates existing documents to the chat; creates new ones as needed.
    
    Args:
        request: ConnectFolderRequest with chat_id, relative_folder, etc.
        
    Returns:
        ConnectFolderResponse with detailed per-file status and summary
        
    Raises:
        HTTPException(404): Chat not found
        HTTPException(400): Invalid folder path or validation error
    """
    # Validate chat exists
    chat = chat_manager.get_chat(request.chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    
    try:
        response = folder_connector.connect_folder_to_chat(
            chat_id=request.chat_id,
            relative_folder=request.relative_folder,
            collection=request.collection,
            recursive=request.recursive,
            reindex=request.reindex,
            chat_manager=chat_manager,
            vector_store_manager=vector_store_manager,
        )
        
        # Return response with optional error handling
        if response.errors and response.added == 0 and response.associated_existing == 0:
            # All files failed
            raise HTTPException(
                status_code=400,
                detail=f"Failed to process folder: {response.errors[0]['error']}"
            )
        
        return response
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Server error: {str(e)}")


# 🔹 NUEVO: Endpoint para servir el PDF físico por doc_id
>>>>>>> b90f43c (Update chat workflow)
@router.get("/files/{doc_id}")
async def get_document_file(doc_id: str):
    pdf_path = settings.UPLOAD_DIR / f"{doc_id}.pdf"
    if not pdf_path.exists():
        candidates = list(settings.UPLOAD_DIR.glob(f"{doc_id}_*.pdf"))
        if not candidates:
            raise HTTPException(status_code=404, detail="Archivo PDF no encontrado")
        pdf_path = candidates[0]

    return StreamingResponse(
        open(pdf_path, "rb"),
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{pdf_path.name}"'},
    )


@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str, request: Request, response: Response):
    session_id = _resolve_session(request, response)
    try:
        ok = documents_service.delete_document(session_id, doc_id)
        if not ok:
            raise HTTPException(status_code=404, detail="No encontrado")

        for f in settings.UPLOAD_DIR.glob(f"{doc_id}_*"):
            try:
                f.unlink()
            except Exception:
                pass

        _status_bucket(session_id).pop(doc_id, None)
        return {"message": f"Documento {doc_id} eliminado"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# CHATS
# ============================================================
@router.post("/chats", response_model=dict)
async def create_chat(payload: Optional[Dict[str, Any]] = None):
    title: Optional[str] = None
    if payload:
        title = payload.get("title") or payload.get("name")
    title = (title or "").strip() or "Nuevo chat"
    chat_id = chat_manager.create_chat(title)
    return {"chat_id": chat_id, "title": title}


@router.get("/chats", response_model=list)
async def list_chats():
    # Crear un nuevo chat con un nombre genérico
    chat_id = chat_manager.create_chat("Nuevo chat")
    return [{"chat_id": chat_id, "title": "Nuevo chat"}]


@router.get("/chats/{chat_id}", response_model=dict)
async def get_chat(chat_id: str):
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat no encontrado")
    return chat


@router.patch("/chats/{chat_id}", response_model=dict)
async def rename_chat(chat_id: str, payload: Dict[str, Any]):
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat no encontrado")

    new_title = (payload.get("title") or payload.get("name") or "").strip()
    if not new_title:
        raise HTTPException(status_code=400, detail="Título no válido")

    chat_manager.rename_chat(chat_id, new_title)
    return {"id": chat_id, "title": new_title}


@router.delete("/chats/{chat_id}", response_model=dict)
async def delete_chat(chat_id: str):
    ok = chat_manager.delete_chat(chat_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Chat no encontrado")
    return {"message": f"Chat {chat_id} eliminado"}

# ============================================================
# UPLOAD ASYNC CON BACKGROUND TASK
# ============================================================
@router.post("/chats/{chat_id}/upload")
async def upload_document_to_chat_async(
    chat_id: str,
    request: Request,
    response: Response,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
):
    session_id = _resolve_session(request, response)

    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat no encontrado")

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Solo PDF")

    doc_id = str(uuid.uuid4())
    saved_path = await documents_service.save_upload(file, doc_id)

    bucket = _status_bucket(session_id)
    bucket[doc_id] = {
        "status": "processing",
        "filename": file.filename,
        "chat_id": chat_id,
        "detail": "Documento recibido. Procesando...",
    }

    background_tasks.add_task(
        documents_service.process_and_attach_to_chat,
        session_id=session_id,
        chat_id=chat_id,
        doc_id=doc_id,
        pdf_path=saved_path,
        filename=file.filename,
        status_dict=bucket,
    )

    return {"doc_id": doc_id, "status": "processing"}


# ============================================================
# STATUS DOCUMENTO ASYNC
# ============================================================
@router.get("/documents/{doc_id}/status")
def document_status(doc_id: str, request: Request, response: Response):
    session_id = _resolve_session(request, response)
    bucket = _status_bucket(session_id)
    data = bucket.get(doc_id)
    if not data:
        docs = vector_store_manager.list_documents(session_id)
        if any((d.get("id") == doc_id) for d in docs):
            return {"doc_id": doc_id, "status": "ready", "detail": "Documento ya procesado."}
        return {"doc_id": doc_id, "status": "unknown"}

    return {
        "doc_id": doc_id,
        "status": data.get("status", "unknown"),
        "chat_id": data.get("chat_id"),
        "filename": data.get("filename"),
        "detail": data.get("detail"),
        "error": data.get("error"),
    }

# ============================================================
# QUERY POR CHAT
# ============================================================
@router.post("/chats/{chat_id}/query", response_model=QueryResponse)
async def query_chat(chat_id: str, payload: QueryRequest, request: Request, response: Response):
    session_id = _resolve_session(request, response)
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat no encontrado")

    start_time = time.time()
    bucket = _status_bucket(session_id)

    chat_manager.add_message(chat_id, {"type": "user", "text": payload.question})
    folder_id = chat.get("folder_path")

    try:
        if folder_id:
            folder_index = vector_store_manager.load_folder_doc_index(session_id, folder_id)
            if folder_index is None:
                chat_manager.add_message(chat_id, {"type": "error", "text": "La carpeta conectada aún no tiene índice vectorial disponible."})
                raise HTTPException(status_code=500, detail="La carpeta conectada aún no tiene índice vectorial disponible.")

            try:
                doc_level_results = folder_index.similarity_search(payload.question, k=settings.FOLDER_TOP_DOCS)
            except Exception as e:
                chat_manager.add_message(chat_id, {"type": "error", "text": f"Error al buscar en el índice de carpeta: {e}"})
                raise HTTPException(status_code=500, detail=f"Error al buscar en el índice de carpeta: {e}")

            doc_ids = list({d.metadata.get("doc_id") for d in doc_level_results if d.metadata.get("doc_id")})
            if not doc_ids:
                chat_manager.add_message(chat_id, {"type": "error", "text": "No se encontraron documentos relevantes en la carpeta."})
                raise HTTPException(status_code=400, detail="No se encontraron documentos relevantes en la carpeta.")

            vector_store = vector_store_manager.get_combined_vector_store(session_id, doc_ids)
            if vector_store is None:
                chat_manager.add_message(chat_id, {"type": "error", "text": "Error creando FAISS combinado para la carpeta."})
                raise HTTPException(status_code=500, detail="Error creando FAISS combinado para la carpeta.")

        else:
            req_doc_ids = getattr(payload, "doc_ids", None)
            doc_ids = req_doc_ids if req_doc_ids else chat_manager.get_documents_for_chat(chat_id)

            if not doc_ids:
                processing = [d for d in bucket.values() if d.get("chat_id") == chat_id and d.get("status") == "processing"]
                if processing:
                    msg = f"Hay {len(processing)} documento(s) procesándose. Intenta de nuevo en unos segundos."
                    chat_manager.add_message(chat_id, {"type": "system", "text": msg})
                    return QueryResponse(answer=msg, sources=[], doc_count=0, processing_time=time.time() - start_time)

                chat_manager.add_message(chat_id, {"type": "error", "text": "No hay documentos asociados a este chat."})
                raise HTTPException(status_code=400, detail="No hay documentos asociados a este chat.")

            vector_store = vector_store_manager.get_or_create_chat_vector_store(session_id, chat_id, doc_ids)
            if vector_store is None:
                chat_manager.add_message(chat_id, {"type": "error", "text": "Error cargando FAISS del chat."})
                raise HTTPException(status_code=500, detail="Error cargando FAISS del chat.")

        retriever = vector_store.as_retriever(search_kwargs={"k": 4})

        if not getattr(settings, "LLM_ENABLED", True):
            source_docs = retriever.get_relevant_documents(payload.question)
            answer = build_answer_without_llm(payload.question, source_docs, max_snippets=2)
        else:
            qa = RetrievalQA.from_chain_type(llm=llm, retriever=retriever, return_source_documents=True)
            result = qa.invoke({"query": payload.question})
            answer = result.get("result", "")
            source_docs = result.get("source_documents", [])

        sources = []
        for s in source_docs:
            src = s.metadata.get("source")
            if src:
                sources.append(Path(src).name)

        chat_manager.add_message(chat_id, {"type": "ai", "text": answer})

        return QueryResponse(
            answer=answer,
            sources=list(set(sources)),
            doc_count=len(doc_ids),
            processing_time=time.time() - start_time,
        )

    except HTTPException:
        raise
    except Exception as e:
        chat_manager.add_message(chat_id, {"type": "error", "text": str(e)})
        raise HTTPException(status_code=500, detail=str(e))
    
# ============================================================  
# QUERY GLOBAL (SIN CHAT)
# ============================================================
@router.post("/query", response_model=QueryResponse)
async def query_all_docs(payload: QueryRequest, request: Request, response: Response):
    session_id = _resolve_session(request, response)
    start_time = time.time()

    available_docs = vector_store_manager.list_documents(session_id)
    if not available_docs:
        raise HTTPException(status_code=400, detail="No hay documentos procesados aún")

    try:
        if payload.use_global_faiss:
            global_store = global_faiss.load()
            if global_store is None:
                doc_ids = [doc["id"] for doc in available_docs]
                global_store = vector_store_manager.get_combined_vector_store(session_id, doc_ids)
                if global_store is None:
                    raise HTTPException(status_code=500, detail="Error creando FAISS combinado")
                global_faiss.save(global_store)

            vector_store = global_store
            doc_ids = [doc["id"] for doc in available_docs]
        else:
            doc_ids = payload.doc_ids or [doc["id"] for doc in available_docs]
            vector_store = vector_store_manager.get_combined_vector_store(session_id, doc_ids)
            if vector_store is None:
                raise HTTPException(status_code=500, detail="Error creando FAISS combinado")

        retriever = vector_store.as_retriever(search_kwargs={"k": 4})

        if not getattr(settings, "LLM_ENABLED", True):
            source_docs = retriever.get_relevant_documents(payload.question)
            answer = build_answer_without_llm(payload.question, source_docs, max_snippets=2)
        else:
            qa = RetrievalQA.from_chain_type(llm=llm, retriever=retriever, return_source_documents=True)
            result = qa.invoke({"query": payload.question})
            answer = result.get("result", "")
            source_docs = result.get("source_documents", [])

        sources = []
        for s in source_docs:
            src = s.metadata.get("source")
            if src:
                sources.append(Path(src).name)

        return QueryResponse(
            answer=answer,
            sources=list(set(sources)),
            doc_count=len(doc_ids),
            processing_time=time.time() - start_time,
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# HEALTH CHECK
# ============================================================
@router.get("/health", response_model=HealthResponse)
async def health_check():
    return HealthResponse(status="ok")


@router.post("/reset")
async def reset_session(request: Request, response: Response):
    session_id = _resolve_session(request, response)
    try:
        vector_store_manager.delete_session_vector_store(session_id)
        DOC_STATUS.pop(session_id, None)
        cleaned = vector_store_manager.cleanup_old_sessions(max_age_hours=settings.SESSION_MAX_AGE_HOURS)
        return {
            "status": "success",
            "message": "Session reset completed",
            "session_id": session_id,
            "sessions_cleaned": cleaned,
            "timestamp": datetime.now().isoformat(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error during session reset: {str(e)}")


@router.post("/sessions/{session_id}/reset")
async def reset_specific_session(session_id: str):
    try:
        vector_store_manager.delete_session_vector_store(session_id)
        DOC_STATUS.pop(session_id, None)
        return {
            "status": "success",
            "message": f"Session {session_id} reset successfully",
            "session_id": session_id,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error resetting session: {str(e)}")


# ============================================================
# FASE FUTURA: conectar carpeta a chat
# ============================================================
@router.post("/chats/{chat_id}/connect-folder")
async def connect_folder_endpoint(
    chat_id: str,
    request: Request,
    response: Response,
    files: List[UploadFile] = File(..., description="PDFs provenientes del navegador (webkitdirectory)"),
):
    """
    El front envía múltiples archivos usando un input type=file con webkitdirectory.
    """
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat no encontrado")

    if not files:
        raise HTTPException(status_code=400, detail="Debes seleccionar al menos un archivo PDF.")

    # Validación rápida del límite
    pdf_files = [f for f in files if f.filename and f.filename.lower().endswith(".pdf")]
    if len(pdf_files) == 0:
        raise HTTPException(status_code=400, detail="No se recibieron PDFs válidos.")

    if len(pdf_files) > settings.MAX_PDFS_PER_FOLDER:
        raise HTTPException(
            status_code=400,
            detail=f"Límite máximo de {settings.MAX_PDFS_PER_FOLDER} PDFs por carpeta.",
        )

    session_id = _resolve_session(request, response)
    result = documents_service.connect_chat_to_folder(session_id, chat_id, pdf_files)

    if result.get("status") != "ok":
        raise HTTPException(status_code=400, detail=result.get("detail", "No se pudo conectar la carpeta"))

    return result