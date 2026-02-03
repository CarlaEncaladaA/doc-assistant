# src/api/document_routes.py

"""
Chat-scoped document routes for upload, index, and query operations.

✅ FIXED BUGS:
- Bug #1: Guarda sources junto con ai_text
- Bug #5.1: Post-procesa respuesta para mover citas al final
- Bug #6: Limpia nombres de archivos (sin prefijos raros)
"""
import json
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


# ✅ FIX Bug #5.1: Helper para post-procesar respuesta y mover citas al final
def post_process_answer_with_sources(answer: str, sources: List[str]) -> str:
    """
    Extrae citas inline [FUENTE: ...] del texto y las mueve al final.
    
    Entrada:  "Texto con [FUENTE: doc.pdf] información."
    Salida:   "Texto con información.\n\n---\nFuentes:\n1. doc.pdf"
    """
    # Patrón para detectar [FUENTE: archivo.pdf]
    source_pattern = r'\[FUENTE:\s*([^\]]+)\]'
    
    # Extraer todas las fuentes mencionadas en el texto
    # inline_sources = re.findall(source_pattern, answer)
    
    # Eliminar las citas inline del texto
    clean_answer = re.sub(source_pattern, '', answer)
    
    # Normalizar saltos de línea (NO destruirlos)
    clean_answer = clean_answer.replace("\r\n", "\n").replace("\r", "\n")

    # Limpiar espacios SOLO dentro de cada línea (sin tocar \n)
    clean_answer = "\n".join(
        re.sub(r"[ \t]+", " ", line).rstrip()
        for line in clean_answer.split("\n")
    ).strip()

    # Reducir exceso de líneas en blanco
    clean_answer = re.sub(r"\n{3,}", "\n\n", clean_answer).strip()
    
    # Combinar fuentes inline con las del parámetro
    #all_sources = list(dict.fromkeys(inline_sources + (sources or [])))  # Remove duplicates, preserve order
    
    # Si no hay fuentes, retornar texto limpio
    #if not all_sources:
        #return clean_answer
    # ✅ FIX Bug Sources: SOLO usar las sources reales del retriever, no las inline
    # Las sources del parámetro vienen del retriever y son confiables
    real_sources = sources or []
    
    # Si no hay fuentes reales, retornar texto limpio
    if not real_sources:
        return clean_answer
    
    # Construir bloque de fuentes al final
    sources_block = "\n\n---\n**Fuentes:**\n"
    for idx, source in enumerate(real_sources, 1):
        # Limpiar nombre de archivo
        clean_source = source.strip()
        sources_block += f"{idx}. {clean_source}\n"
    
    return clean_answer + sources_block


# ✅ FIX Bug #4: Limpiar nombres de archivos
def clean_filename(filename: str) -> str:
    """
    Limpia el nombre del archivo removiendo prefijos raros.
    
    Entrada:  "PRUEBA3_NombreOriginal.pdf"
    Salida:   "NombreOriginal.pdf"
    """
    # ✅ MEJORADO: Remover cualquier patrón de prefijo común
    # Patrones: WORD_DIGIT_, WORD_, DIGIT_WORD_, etc.
    patterns = [
        r'^[A-Z]+\d*_+',      # PRUEBA3_, TEST_
        r'^\d+_+',             # 123_
        r'^[A-Z]+_+',          # ABC_
        r'^\w+\d+_+',          # test123_
    ]
    
    cleaned = filename
    for pattern in patterns:
        cleaned = re.sub(pattern, '', cleaned, count=1)
        # Si removió algo, detener
        if cleaned != filename:
            break
    
    # Si después de limpiar queda vacío, usar el original
    if not cleaned or not cleaned.strip():
        return filename
    
    # Remover caracteres no válidos pero mantener espacios, guiones, puntos
    cleaned = re.sub(r'[^\w\s\.-]', '_', cleaned)
    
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
    """
    try:
        chat_manager = ChatManager()
        
        chat = chat_manager.get_chat(chat_id)
        if not chat:
            raise HTTPException(
                status_code=404,
                detail="Chat not found. Create a chat first (POST /chats) before querying documents.",
            )
        
        print(f"Saving user message to chat {chat_id}: {request.question[:50]}...")
        chat_manager.add_message(chat_id, {
            "type": "user",
            "text": request.question,
        })
        print("User message saved successfully")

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

        # ✅ FIX Bug #1: Guardar tanto el answer como las sources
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
        try:
            chat_manager = ChatManager()
            chat_manager.add_message(chat_id, {
                "type": "error",
                "text": f"Error: {str(e)}",
            })
        except:
            pass

        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


@router.delete("/chats/{chat_id}/documents/{doc_id}")
async def delete_chat_document(chat_id: str, doc_id: str):
    """Delete a document from a specific chat."""
    try:
        result = await chat_documents_service.delete_chat_document(chat_id, doc_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Delete failed: {str(e)}")