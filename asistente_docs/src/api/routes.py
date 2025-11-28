"""
API route handlers for the Document Assistant
"""
import time
import shutil
import uuid
from pathlib import Path
from typing import List, Dict, Any, Optional
from fastapi.responses import StreamingResponse
import json
from fastapi import APIRouter
from ..core.events import event_bus
from ..core.workspace_manager import WorkspaceManager

from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks,  File
from langchain.chains import RetrievalQA

from ..core import DocumentProcessor
from ..models import (
    UploadResponse,
    DocumentInfo,
    HealthResponse
)
from ..core.chat_manager import ChatManager
from ..services.documents_service import DocumentsService
from ..core.config import settings
from ..core.vector_store import VectorStoreManager
from ..core.workspace_manager import WorkspaceManager
from ..models.schemas import QueryRequest, QueryResponse
from ..models.llm import LocalAPILLM
from langchain.chains import RetrievalQA

# ⭐ FAISS GLOBAL
from ..core.global_faiss_manager import GlobalFaissManager

router = APIRouter()

# Global instances
document_processor = DocumentProcessor()
vector_store_manager = VectorStoreManager()
llm = LocalAPILLM()
chat_manager = ChatManager()
documents_service = DocumentsService()

global_faiss = GlobalFaissManager()

workspace_manager = WorkspaceManager()

router = APIRouter()

# Estado en memoria para uploads async
DOC_STATUS: Dict[str, Dict[str, Any]] = {}

@router.get("/")
async def root():
    return {"message": "Asistente de Documentos API funcionando ✅"}

# ============================================================
# DOCUMENTS
# ============================================================
@router.post("/upload", response_model=UploadResponse)
async def upload_document(file: UploadFile = File(...)):
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    temp_path = settings.UPLOAD_DIR / f"temp_{uuid.uuid4()}.pdf"
    try:
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        doc_id, processed_docs = document_processor.process_pdf(temp_path)

        # Crear FAISS por documento
        vector_store_manager.create_vector_store(doc_id, processed_docs, file.filename)

        final_path = settings.UPLOAD_DIR / f"{doc_id}_{file.filename}"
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
async def list_documents():
    docs = vector_store_manager.list_documents()
    return [DocumentInfo(**d) for d in docs]


# 🔹 NUEVO: Endpoint para servir el PDF físico por doc_id
@router.get("/files/{doc_id}")
async def get_document_file(doc_id: str):
    """
    Devuelve el PDF físico asociado a un doc_id.

    Soporta:
    - {doc_id}.pdf  (formato nuevo)
    - {doc_id}_<filename>.pdf  (compatibilidad con uploads antiguos)
    """
    # 1) Intentar primero con {doc_id}.pdf
    pdf_path = settings.UPLOAD_DIR / f"{doc_id}.pdf"

    if not pdf_path.exists():
        # 2) Compatibilidad: {doc_id}_<filename>.pdf
        candidates = list(settings.UPLOAD_DIR.glob(f"{doc_id}_*.pdf"))
        if not candidates:
            raise HTTPException(status_code=404, detail="Archivo PDF no encontrado")
        pdf_path = candidates[0]

    # Devolver el archivo como PDF inline
    return StreamingResponse(
        open(pdf_path, "rb"),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{pdf_path.name}"'
        }
    )


@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str):
    """Elimina un documento y sincroniza FAISS global."""
    try:
        ok = documents_service.delete_document(doc_id)
        if not ok:
            raise HTTPException(status_code=404, detail="No encontrado")

        # borrar PDFs físicos antiguos (compatibilidad con upload viejo)
        for f in settings.UPLOAD_DIR.glob(f"{doc_id}_*"):
            try:
                f.unlink()
            except Exception:
                pass

        DOC_STATUS.pop(doc_id, None)
        return {"message": f"Documento {doc_id} eliminado"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# CHATS
# ============================================================
@router.post("/chats", response_model=dict)
async def create_chat():
    chat_id = chat_manager.create_chat()
    return {"chat_id": chat_id}


@router.get("/chats", response_model=list)
async def list_chats():
    return chat_manager.list_chats()


@router.get("/chats/{chat_id}", response_model=dict)
async def get_chat(chat_id: str):
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat no encontrado")
    return chat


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
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat no encontrado")

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Solo PDF")

    doc_id = str(uuid.uuid4())

    saved_path = await documents_service.save_upload(file, doc_id)

    DOC_STATUS[doc_id] = {
        "status": "processing",
        "filename": file.filename,
        "chat_id": chat_id,
        "detail": "Documento recibido. Procesando..."
    }

    background_tasks.add_task(
        documents_service.process_and_attach_to_chat,
        chat_id=chat_id,
        doc_id=doc_id,
        pdf_path=saved_path,
        filename=file.filename,
        status_dict=DOC_STATUS
    )

    return {"doc_id": doc_id, "status": "processing"}


# ============================================================
# STATUS DOCUMENTO ASYNC
# ============================================================
@router.get("/documents/{doc_id}/status")
def document_status(doc_id: str):
    return DOC_STATUS.get(doc_id, {"status": "unknown"})


# ============================================================
# QUERY POR CHAT
# ============================================================
@router.post("/chats/{chat_id}/query", response_model=QueryResponse)
async def query_chat(chat_id: str, request: QueryRequest):
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat no encontrado")

    start_time = time.time()

    # ¿El chat tiene carpeta conectada?
    folder_id = chat.get("folder_path")  # aquí guardamos folder_id

    # ------------------------------------------------------
    # MODO 1: Chat conectado a carpeta (servidor de 200–1000 PDFs)
    # ------------------------------------------------------
    if folder_id:
        folder_index = vector_store_manager.load_folder_doc_index(folder_id)
        if folder_index is None:
            raise HTTPException(
                status_code=500,
                detail="La carpeta conectada aún no tiene índice vectorial disponible.",
            )

        try:
            # Selección rápida de documentos candidatos
            doc_level_results = folder_index.similarity_search(
                request.question,
                k=settings.FOLDER_TOP_DOCS,
            )
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Error al buscar en el índice de carpeta: {e}",
            )

        doc_ids = list({
            d.metadata.get("doc_id")
            for d in doc_level_results
            if d.metadata.get("doc_id")
        })

        if not doc_ids:
            raise HTTPException(
                status_code=400,
                detail="No se encontraron documentos relevantes en la carpeta.",
            )

        vector_store = vector_store_manager.get_combined_vector_store(doc_ids)
        if vector_store is None:
            raise HTTPException(
                status_code=500,
                detail="Error creando FAISS combinado para la carpeta.",
            )

    # ------------------------------------------------------
    # MODO 2: Chat normal con 'Cargar PDF' (colección pequeña/mediana)
    # ------------------------------------------------------
    else:
        # si el front manda doc_ids, usamos esos; si no, todos los del chat
        req_doc_ids = getattr(request, "doc_ids", None)
        if req_doc_ids:
            doc_ids = req_doc_ids
        else:
            doc_ids = chat_manager.get_documents_for_chat(chat_id)

        if not doc_ids:
            raise HTTPException(
                status_code=400,
                detail="No hay documentos asociados a este chat.",
            )

        vector_store = vector_store_manager.get_or_create_chat_vector_store(chat_id, doc_ids)
        if vector_store is None:
            raise HTTPException(
                status_code=500,
                detail="Error cargando FAISS del chat.",
            )

    # ------------------------------------------------------
    # Construir QA chain y responder
    # ------------------------------------------------------
    retriever = vector_store.as_retriever(search_kwargs={"k": 2})
    qa = RetrievalQA.from_chain_type(
        llm=llm,
        retriever=retriever,
        return_source_documents=True,
    )

    try:
        result = qa.invoke({"query": request.question})
        answer = result.get("result", "")
        source_docs = result.get("source_documents", [])

        sources = []
        for s in source_docs:
            src = s.metadata.get("source", None)
            if src:
                sources.append(Path(src).name)

        # Persistir mensajes
        chat_manager.add_message(chat_id, {"type": "user", "text": request.question})
        chat_manager.add_message(chat_id, {"type": "ai", "text": answer})

        return QueryResponse(
            answer=answer,
            sources=list(set(sources)),
            doc_count=len(doc_ids),
            processing_time=time.time() - start_time,
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ============================================================
# QUERY GLOBAL (SIN CHAT)
# ============================================================
@router.post("/query", response_model=QueryResponse)
async def query_all_docs(request: QueryRequest):
    start_time = time.time()

    available_docs = vector_store_manager.list_documents()
    if not available_docs:
        raise HTTPException(status_code=400, detail="No hay documentos procesados aún")

    try:
        if request.use_global_faiss:
            global_store = global_faiss.load()
            if global_store is None:
                doc_ids = [doc["id"] for doc in available_docs]
                global_store = vector_store_manager.get_combined_vector_store(doc_ids)
                if global_store is None:
                    raise HTTPException(status_code=500, detail="Error creando FAISS combinado")
                global_faiss.save(global_store)

            vector_store = global_store
            doc_ids = [doc["id"] for doc in available_docs]
        else:
            doc_ids = request.doc_ids or [doc["id"] for doc in available_docs]
            vector_store = vector_store_manager.get_combined_vector_store(doc_ids)
            if vector_store is None:
                raise HTTPException(status_code=500, detail="Error creando FAISS combinado")

        retriever = vector_store.as_retriever(search_kwargs={"k": 2})
        qa = RetrievalQA.from_chain_type(
            llm=llm,
            retriever=retriever,
            return_source_documents=True
        )

        result = qa.invoke({"query": request.question})
        answer = result.get("result", "")
        source_docs = result.get("source_documents", [])

        sources = []
        for s in source_docs:
            src = s.metadata.get("source", None)
            if src:
                sources.append(Path(src).name)

        return QueryResponse(
            answer=answer,
            sources=list(set(sources)),
            doc_count=len(doc_ids),
            processing_time=time.time() - start_time
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# HEALTH CHECK
# ============================================================
@router.get("/health", response_model=HealthResponse)
async def health_check():
    return HealthResponse(status="ok")


# ============================================================
# FASE FUTURA: conectar carpeta a chat
# ============================================================
@router.post("/chats/{chat_id}/connect-folder")
async def connect_folder_endpoint(
    chat_id: str,
    files: List[UploadFile] = File(..., description="PDFs provenientes del navegador (webkitdirectory)"),
):
    """
    Conecta un chat a una 'carpeta lógica' de muchos PDFs.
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

    result = documents_service.connect_chat_to_folder(chat_id, pdf_files)

    if result.get("status") != "ok":
        raise HTTPException(status_code=400, detail=result.get("detail", "No se pudo conectar la carpeta"))

    return result

# ============================================================
#               SSE EVENTS (WORKSPACE REALTIME)
# ============================================================
@router.get("/events/workspace")
async def workspace_events():
    async def event_stream():
        async for ev in event_bus.subscribe():
            yield f"data: {json.dumps(ev)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


# ============================================================
#               WORKSPACES CRUD (MongoDB)
# ============================================================
@router.post("/workspaces", response_model=dict)
async def create_workspace():
    ws = workspace_manager.create_workspace()
    return ws


@router.get("/workspaces", response_model=list)
async def list_workspaces():
    return workspace_manager.list_workspaces()


@router.get("/workspaces/{workspace_id}", response_model=dict)
async def get_workspace(workspace_id: str):
    ws = workspace_manager.get_workspace(workspace_id)
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace no encontrado")
    return ws


@router.patch("/workspaces/{workspace_id}", response_model=dict)
async def patch_workspace(workspace_id: str, patch: Dict[str, Any]):
    ok = workspace_manager.update_workspace(workspace_id, patch)
    if not ok:
        raise HTTPException(status_code=404, detail="Workspace no encontrado")
    return {"status": "ok"}


@router.delete("/workspaces/{workspace_id}", response_model=dict)
async def delete_workspace(workspace_id: str):
    ok = workspace_manager.delete_workspace(workspace_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Workspace no encontrado")
    return {"status": "deleted"}