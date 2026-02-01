# src/api/document_routes.py

"""
Chat-scoped document routes for upload, index, and query operations.

✅ FIXED BUGS:
- Bug A/B: Mensajes se persisten correctamente
- Bug C: Respuestas bien formateadas
- Bug D: Nombres de archivo originales preservados
- Bug #1: Guarda sources junto con ai_text
"""
import json
import os
import shutil
import time
import uuid
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import StreamingResponse
from langchain.chains import RetrievalQA

from ..core import DocumentProcessor
from ..core.config import settings
from ..core.session import session_manager
from ..core.vector_store import VectorStoreManager
from ..core.chat_manager import ChatManager
from ..models import DocumentInfo, UploadResponse
from ..utils.llm import LocalAPILLM
from ..models.schemas import QueryRequest, QueryResponse
from ..services.chat_documents_service import ChatDocumentsService
from ..utils.llm_fallback import build_answer_without_llm

router = APIRouter()
document_processor = DocumentProcessor()
vector_store_manager = VectorStoreManager()
llm = LocalAPILLM()
chat_documents_service = ChatDocumentsService()

DOC_STATUS: Dict[str, Dict[str, Dict[str, Any]]] = {}


# ✅ FIX Bug C: Helper para limpiar cualquier cita inline residual
def post_process_answer_with_sources(answer: str, sources: List[str]) -> str:
    """
    ✅ FIX Bug C: 
    - Limpia cualquier cita inline [FUENTE: ...] residual
    - Preserva el formato (párrafos, listas)
    - Las fuentes se muestran por separado en el frontend
    """
    # Patrón para detectar [FUENTE: archivo.pdf] o variantes
    source_pattern = r'\[FUENTE:\s*[^\]]+\]'
    
    # Eliminar las citas inline del texto
    clean_answer = re.sub(source_pattern, '', answer)
    
    # También limpiar patrones como "--- Fragmento de archivo.pdf ---"
    fragment_pattern = r'---\s*Fragmento de\s*[^-]+---'
    clean_answer = re.sub(fragment_pattern, '', clean_answer)
    
    # Limpiar líneas vacías múltiples pero PRESERVAR párrafos (máximo 2 newlines)
    clean_answer = re.sub(r'\n{3,}', '\n\n', clean_answer)
    
    # Limpiar espacios múltiples dentro de líneas
    clean_answer = re.sub(r'[ \t]+', ' ', clean_answer)
    
    # Limpiar espacios al inicio/final de líneas
    lines = clean_answer.split('\n')
    lines = [line.strip() for line in lines]
    clean_answer = '\n'.join(lines)
    
    # Eliminar líneas vacías al principio y final
    clean_answer = clean_answer.strip()
    
    # NO agregamos el bloque de fuentes aquí - el frontend lo muestra con SourcesCitation
    return clean_answer


# ✅ FIX Bug D: Helper para extraer el nombre original del archivo
def clean_filename(filename: str) -> str:
    """
    ✅ FIX Bug D: Extrae el nombre original del archivo, removiendo:
    - Prefijos de ruta (ej: "carpeta/subcarpeta/archivo.pdf" → "archivo.pdf")
    - Prefijos tipo timestamp o identificadores (ej: "1234567890_archivo.pdf" → "archivo.pdf")
    - Prefijos alfanuméricos con guión bajo (ej: "PRUEBA3_archivo.pdf" → "archivo.pdf")
    
    IMPORTANTE: Retorna el nombre ORIGINAL para mostrar al usuario.
    El almacenamiento interno puede usar un ID diferente.
    """
    import os
    
    # 1. Extraer solo el nombre del archivo (sin ruta)
    # Manejar tanto / como \ (Windows paths)
    basename = os.path.basename(filename.replace('\\', '/'))
    
    # Si está vacío, usar original
    if not basename:
        return filename
    
    # 2. Remover prefijos comunes que el navegador o sistema añaden
    # Patrón: PREFIJO_resto.pdf donde PREFIJO es mayúsculas+números
    cleaned = re.sub(r'^[A-Z]+\d*_+', '', basename)
    
    # Patrón: timestamp largo al inicio (ej: 1234567890_)
    cleaned = re.sub(r'^\d{10,}_+', '', cleaned)
    
    # Patrón: UUID al inicio (ej: abc123-def456_)
    cleaned = re.sub(r'^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}_+', '', cleaned, flags=re.IGNORECASE)
    
    # 3. Si después de limpiar queda vacío o sin extensión pdf, usar el basename original
    if not cleaned or not cleaned.strip() or not cleaned.lower().endswith('.pdf'):
        return basename
    
    return cleaned.strip()


@router.post("/chats/{chat_id}/documents/upload")
async def upload_chat_document(
    chat_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    request: Request = None,
    response: Response = None
):
    """
    Upload and process a document for a specific chat.
    
    ✅ FIX Bug #6: Limpia nombre de archivo antes de procesar
    """
    try:
        if not file.filename.lower().endswith('.pdf'):
            raise HTTPException(status_code=400, detail="Only PDF files are supported")

        # ✅ FIX Bug #6: Limpiar nombre de archivo
        original_filename = file.filename
        cleaned_filename = clean_filename(original_filename)
        
        # Crear nuevo UploadFile con nombre limpio
        file.filename = cleaned_filename

        result = await chat_documents_service.upload_and_index_pdf(
            chat_id=chat_id,
            file=file
        )

        chat_manager = ChatManager()
        try:
            chat_manager.repo.activate_chat(chat_id)
        except Exception as e:
            print(f"Warning: Could not activate chat {chat_id}: {e}")

        chat_manager.add_message(chat_id, {
            "type": "document",
            "text": f"Documento '{cleaned_filename}' subido y procesado exitosamente.",
        })

        return result

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.post("/chats/{chat_id}/documents/upload-folder")
async def upload_chat_folder(
    chat_id: str,
    files: List[UploadFile] = File(...),
):
    """
    Upload and process multiple PDF documents for a specific chat.
    
    ✅ FIX Bug #6: Limpia nombres de archivos antes de procesar
    """
    try:
        if not files:
            raise HTTPException(status_code=400, detail="No files provided")

        # ✅ FIX Bug #6: Limpiar nombres de todos los archivos
        cleaned_files = []
        for file in files:
            if not file.filename.lower().endswith('.pdf'):
                raise HTTPException(status_code=400, detail=f"Only PDF files are supported. Invalid file: {file.filename}")
            
            # Limpiar nombre
            original_name = file.filename
            cleaned_name = clean_filename(original_name)
            file.filename = cleaned_name
            cleaned_files.append(file)

        result = await chat_documents_service.upload_and_index_folder(
            chat_id=chat_id,
            files=cleaned_files
        )

        chat_manager = ChatManager()
        try:
            chat_manager.repo.activate_chat(chat_id)
        except Exception as e:
            print(f"Warning: Could not activate chat {chat_id}: {e}")

        chat_manager.add_message(chat_id, {
            "type": "document",
            "text": f"Carpeta conectada: {len(cleaned_files)} PDFs subidos y procesados.",
        })

        return result

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Folder upload failed: {str(e)}")


@router.post("/chats/{chat_id}/documents/index")
async def index_chat_documents(chat_id: str, background_tasks: BackgroundTasks):
    """Index documents for a specific chat."""
    try:
        result = await chat_documents_service.index_chat_documents(chat_id, background_tasks)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Indexing failed: {str(e)}")


@router.get("/chats/{chat_id}/documents")
async def list_chat_documents(chat_id: str):
    """List all documents for a specific chat."""
    try:
        documents = chat_documents_service.get_chat_documents(chat_id)
        return {"documents": documents}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list documents: {str(e)}")


@router.post("/chats/{chat_id}/documents/query", response_model=QueryResponse)
def query_chat_documents(chat_id: str, request: QueryRequest):
    """
    Query documents for a specific chat.
    
    ✅ FIX Bug #1: Guarda sources junto con ai_text
    ✅ FIX Bug #5.1: Post-procesa respuesta para mover citas al final
    ✅ FIX Bug A/B: NO guarda mensaje del usuario (el frontend lo hace vía /messages)
    """
    try:
        chat_manager = ChatManager()
        
        chat = chat_manager.get_chat(chat_id)
        if not chat:
            raise HTTPException(
                status_code=404,
                detail="Chat not found. Create a chat first (POST /chats) before querying documents.",
            )
        
        # ✅ FIX Bug A/B: El frontend ya persiste el mensaje del usuario vía POST /chats/{id}/messages
        # NO duplicamos aquí para evitar mensajes dobles
        print(f"Processing query for chat {chat_id}: {request.question[:50]}...")

        result = chat_documents_service.query_chat_documents(
            chat_id=chat_id,
            question=request.question,
            doc_ids=request.doc_ids,
            k=request.k
        )

        # ✅ FIX Bug #5.1: Post-procesar respuesta para mover citas al final
        raw_answer = result["answer"]
        sources = result.get("sources", [])
        processed_answer = post_process_answer_with_sources(raw_answer, sources)

        # ✅ FIX Bug #1: Guardar AI response con sources en el último mensaje del usuario
        print(f"Updating last message in chat {chat_id} with AI response and sources...")
        chat_manager.update_last_message(chat_id, processed_answer, sources)
        print("Last message and sources updated successfully")

        return {
            "answer": processed_answer,
            "sources": sources,
            "doc_count": result.get("doc_count", 0),
            "processing_time": result.get("processing_time", 0),
            "session_id": result.get("session_id", chat_id),
        }
    except Exception as e:
        print(f"Error in query_chat_documents: {str(e)}")
        # ✅ El frontend también persiste errores, no duplicamos aquí
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")
@router.delete("/chats/{chat_id}/documents/{doc_id}")
async def delete_chat_document(chat_id: str, doc_id: str):
    """Delete a document from a specific chat."""
    try:
        result = await chat_documents_service.delete_chat_document(chat_id, doc_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Delete failed: {str(e)}")