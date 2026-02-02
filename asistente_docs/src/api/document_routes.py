# src/api/document_routes.py

"""
Chat-scoped document routes for upload, index, and query operations.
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


def post_process_answer_with_sources(answer: str, sources: List[str]) -> str:
    """
    Remove inline source citations from the answer text.
    Sources are displayed separately in the frontend.
    """
    # Remove [FUENTE: ...] patterns
    clean_answer = re.sub(r'\[FUENTE:\s*[^\]]+\]', '', answer)
    return clean_answer.strip()


def clean_filename(filename: str) -> str:
    """
    Extract the original filename, removing path prefixes.
    """
    import os
    return os.path.basename(filename.replace('\\', '/')) or filename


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
    """
    try:
        if not file.filename.lower().endswith('.pdf'):
            raise HTTPException(status_code=400, detail="Only PDF files are supported")

        original_filename = file.filename
        cleaned_filename = clean_filename(original_filename)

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
    """
    try:
        if not files:
            raise HTTPException(status_code=400, detail="No files provided")

        cleaned_files = []
        for file in files:
            if not file.filename.lower().endswith('.pdf'):
                raise HTTPException(status_code=400, detail=f"Only PDF files are supported. Invalid file: {file.filename}")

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
    """
    try:
        chat_manager = ChatManager()

        chat = chat_manager.get_chat(chat_id)
        if not chat:
            raise HTTPException(
                status_code=404,
                detail="Chat not found. Create a chat first (POST /chats) before querying documents.",
            )

        print(f"Processing query for chat {chat_id}: {request.question[:50]}...")

        result = chat_documents_service.query_chat_documents(
            chat_id=chat_id,
            question=request.question,
            doc_ids=request.doc_ids,
            k=request.k
        )

        raw_answer = result["answer"]
        sources = result.get("sources", [])
        processed_answer = post_process_answer_with_sources(raw_answer, sources)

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
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")
@router.delete("/chats/{chat_id}/documents/{doc_id}")
async def delete_chat_document(chat_id: str, doc_id: str):
    """Delete a document from a specific chat."""
    try:
        result = await chat_documents_service.delete_chat_document(chat_id, doc_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Delete failed: {str(e)}")