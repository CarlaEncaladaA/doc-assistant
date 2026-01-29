"""Chat-scoped document routes for upload, index, and query operations."""
import json
import shutil
import time
import uuid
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

# Estado en memoria por sesión (no rompe compatibilidad)
DOC_STATUS: Dict[str, Dict[str, Dict[str, Any]]] = {}



@router.post("/chats/{chat_id}/documents/upload")
async def upload_chat_document(
    chat_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    request: Request = None,
    response: Response = None
):
    """Upload and process a document for a specific chat."""
    try:
        # Validate file type
        if not file.filename.lower().endswith('.pdf'):
            raise HTTPException(status_code=400, detail="Only PDF files are supported")

        # Upload and index the document
        result = await chat_documents_service.upload_and_index_pdf(
            chat_id=chat_id,
            file=file
        )

        # Save document upload message to chat
        chat_manager = ChatManager()
        chat_manager.add_message(chat_id, {
            "type": "document",
            "text": f"Documento '{file.filename}' subido y procesado exitosamente.",
        })

        return result

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.post("/chats/{chat_id}/documents/upload-folder")
async def upload_chat_folder(
    chat_id: str,
    files: List[UploadFile] = File(...),
):
    """Upload and process multiple PDF documents for a specific chat."""
    try:
        if not files:
            raise HTTPException(status_code=400, detail="No files provided")

        # Validate all files are PDFs
        for file in files:
            if not file.filename.lower().endswith('.pdf'):
                raise HTTPException(status_code=400, detail=f"Only PDF files are supported. Invalid file: {file.filename}")

        # Upload and index the documents
        result = await chat_documents_service.upload_and_index_folder(
            chat_id=chat_id,
            files=files
        )

        # Save folder upload message to chat
        chat_manager = ChatManager()
        file_names = [f.filename for f in files]
        chat_manager.add_message(chat_id, {
            "type": "document",
            "text": f"Carpeta conectada: {len(files)} PDFs subidos y procesados.",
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
    """Query documents for a specific chat."""
    try:
        chat_manager = ChatManager()
        
        # Asegurar que el chat exista.
        # (ChatManager.create_chat() genera un id nuevo, por eso aquí no intentamos
        # crear un chat con un id forzado: eso daba TypeError y rompía consultas.)
        chat = chat_manager.get_chat(chat_id)
        if not chat:
            raise HTTPException(
                status_code=404,
                detail="Chat not found. Create a chat first (POST /chats) before querying documents.",
            )
        
        # Save user message to chat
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

        # Save AI response to chat
        print(f"Updating last message in chat {chat_id} with AI response: {result['answer'][:50]}...")
        chat_manager.update_last_message(chat_id, result["answer"])
        print("Last message updated successfully")

        return result
    except Exception as e:
        print(f"Error in query_chat_documents: {str(e)}")
        # Save error message to chat
        try:
            chat_manager = ChatManager()
            chat_manager.add_message(chat_id, {
                "type": "error",
                "text": f"Error: {str(e)}",
            })
        except:
            pass  # Don't fail if we can't save the error

        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


@router.delete("/chats/{chat_id}/documents/{doc_id}")
async def delete_chat_document(chat_id: str, doc_id: str):
    """Delete a document from a specific chat."""
    try:
        result = await chat_documents_service.delete_chat_document(chat_id, doc_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Delete failed: {str(e)}")