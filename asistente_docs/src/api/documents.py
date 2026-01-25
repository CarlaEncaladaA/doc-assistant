# src/api/documents.py
from fastapi import APIRouter, UploadFile, File, BackgroundTasks, HTTPException
from typing import List, Dict, Any
import uuid

from ..services.documents_service import DocumentsService
from ..core.config import settings

router = APIRouter(tags=["documents"])

documents_service = DocumentsService()

# Estado simple en memoria (por ahora).
# Luego lo puedes mover a Mongo sin problema.
DOC_STATUS: Dict[str, Dict[str, Any]] = {}


@router.post("/chats/{chat_id}/upload")
async def upload_document(
    chat_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    """
    El procesamiento (chunks + embeddings + FAISS) va en background.
    """
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Solo se permiten archivos PDF")

    doc_id = str(uuid.uuid4())

    # 1) Guardar archivo físicamente primero (rápido)
    try:
        saved_path = await documents_service.save_upload(file, doc_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"No se pudo guardar PDF: {e}")

    # 2) Marcar estado "processing"
    DOC_STATUS[doc_id] = {
        "status": "processing",
        "filename": file.filename,
        "chat_id": chat_id,
        "detail": "Documento recibido. Procesando en segundo plano..."
    }

    # 3) Lanzar background real
    background_tasks.add_task(
        documents_service.process_and_attach_to_chat,
        session_id=settings.DEFAULT_SESSION_ID,
        chat_id=chat_id,
        doc_id=doc_id,
        pdf_path=saved_path,
        filename=file.filename,
        status_dict=DOC_STATUS,
    )

    # 4) Respuesta inmediata
    return {
        "status": "processing",
        "message": "Documento recibido. Comenzando procesamiento en segundo plano.",
        "doc_id": doc_id,
        "filename": file.filename
    }


@router.get("/documents")
def list_documents():
    """Lista todos los documentos registrados."""
    return documents_service.list_documents()


@router.get("/documents/{doc_id}/status")
def document_status(doc_id: str):
    """
    Endpoint opcional para polling del frontend.
    No rompe nada si no lo usas.
    """
    if doc_id not in DOC_STATUS:
        return {"status": "unknown", "detail": "No existe o fue reiniciado el servidor"}
    return DOC_STATUS[doc_id]


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: str):
    ok = documents_service.delete_document(settings.DEFAULT_SESSION_ID, doc_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
    DOC_STATUS.pop(doc_id, None)
    return {"status": "deleted", "doc_id": doc_id}