"""
API route handlers for the Document Assistant
"""
import time
import shutil
import uuid
from pathlib import Path
from typing import List

from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from langchain.chains import RetrievalQA

from ..core import settings, DocumentProcessor, VectorStoreManager
from ..models import LocalAPILLM, QueryRequest, QueryResponse, UploadResponse, DocumentInfo, HealthResponse
from ..core.chat_manager import ChatManager

router = APIRouter()

# Global instances (singletons)
document_processor = DocumentProcessor()
vector_store_manager = VectorStoreManager()
llm = LocalAPILLM()
chat_manager = ChatManager()


def get_qa_chain(retriever):
    """Get or create QA chain with the provided retriever"""
    return RetrievalQA.from_chain_type(
        llm=llm,
        chain_type="stuff",
        retriever=retriever,
        return_source_documents=True
    )


@router.get("/", response_model=dict)
async def root():
    """Root endpoint with API information"""
    return {
        "message": "Asistente de Documentos API",
        "description": "API REST para consultas inteligentes en documentos PDF",
        "features": {
            "free": "100% Gratuito - DeepSeek R1 + HuggingFace embeddings",
            "fast": "Súper Rápido - Caché inteligente y persistencia",
            "multi_doc": "Multi-documento - Múltiples PDFs simultáneamente",
            "private": "Privado - Todo procesado localmente"
        },
        "endpoints": {
            "docs": "/docs - Documentación interactiva",
            "upload": "POST /upload - Cargar documento PDF",
            "query": "POST /query - Realizar consulta",
            "documents": "GET /documents - Listar documentos",
            "health": "GET /health - Estado del sistema"
        }
    }


@router.post("/upload", response_model=UploadResponse)
async def upload_document(file: UploadFile = File(...)):
    """Upload and process a PDF document (global)."""
    start_time = time.time()

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Solo se permiten archivos PDF")

    try:
        temp_filename = f"temp_{uuid.uuid4().hex}.pdf"
        temp_path = settings.UPLOAD_DIR / temp_filename

        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        doc_id, processed_docs = document_processor.process_pdf(temp_path)

        if vector_store_manager.document_exists(doc_id):
            if temp_path.exists():
                temp_path.unlink()

            processing_time = time.time() - start_time
            return UploadResponse(
                message="Documento ya existe en la base de datos",
                document_id=doc_id,
                filename=file.filename,
                chunks_created=0,
                processing_time=processing_time
            )

        vector_store_manager.create_vector_store(doc_id, processed_docs, file.filename)

        final_path = settings.UPLOAD_DIR / f"{doc_id}_{file.filename}"

        if final_path.exists():
            final_path.unlink()

        temp_path.rename(final_path)

        processing_time = time.time() - start_time

        return UploadResponse(
            message="Documento procesado exitosamente",
            document_id=doc_id,
            filename=file.filename,
            chunks_created=len(processed_docs),
            processing_time=processing_time
        )

    except Exception as e:
        if "temp_path" in locals() and temp_path.exists():
            temp_path.unlink()
        raise HTTPException(status_code=500, detail=f"Error procesando documento: {str(e)}")


@router.post("/query", response_model=QueryResponse)
async def query_documents(request: QueryRequest):
    """Query the uploaded documents (modo global, sin chat)"""
    start_time = time.time()

    try:
        available_docs = vector_store_manager.list_documents()

        if not available_docs:
            raise HTTPException(status_code=404, detail="No hay documentos cargados")

        if request.doc_ids:
            target_docs = [doc for doc in available_docs if doc["id"] in request.doc_ids]
            if not target_docs:
                raise HTTPException(status_code=404, detail="Documentos especificados no encontrados")
            doc_ids = request.doc_ids
        else:
            doc_ids = [doc["id"] for doc in available_docs]

        vector_store = vector_store_manager.get_combined_vector_store(doc_ids)
        if vector_store is None:
            raise HTTPException(status_code=500, detail="Error cargando base de datos vectorial")

        # Reducimos k a 2 para más velocidad
        retriever = vector_store.as_retriever(search_kwargs={"k": 2})
        qa = get_qa_chain(retriever)

        result = qa.invoke({"query": request.question})

        answer = result.get("result", "No se pudo obtener respuesta")
        source_docs = result.get("source_documents", [])

        sources = []
        for source_doc in source_docs:
            if hasattr(source_doc, 'metadata') and 'source' in source_doc.metadata:
                source_path = Path(source_doc.metadata['source'])
                sources.append(source_path.name)

        processing_time = time.time() - start_time

        return QueryResponse(
            answer=answer,
            sources=list(set(sources)),
            doc_count=len(doc_ids),
            processing_time=processing_time
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error realizando consulta: {str(e)}")


@router.get("/documents", response_model=List[DocumentInfo])
async def list_documents():
    """List all uploaded documents"""
    try:
        documents = vector_store_manager.list_documents()
        return [DocumentInfo(**doc) for doc in documents]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error listando documentos: {str(e)}")


@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str):
    """Delete a specific document"""
    try:
        success = vector_store_manager.delete_vector_store(doc_id)

        if not success:
            raise HTTPException(status_code=404, detail="Documento no encontrado")

        for file_path in settings.UPLOAD_DIR.glob(f"{doc_id}_*"):
            try:
                file_path.unlink()
            except Exception:
                pass

        return {"message": f"Documento {doc_id} eliminado exitosamente"}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error eliminando documento: {str(e)}")


@router.post("/chats", response_model=dict)
async def create_chat():
    """Create a new chat session."""
    chat_id = chat_manager.create_chat()
    return {"chat_id": chat_id}


@router.get("/chats", response_model=list)
async def list_chats():
    """List all chat sessions."""
    return chat_manager.list_chats()


@router.get("/chats/{chat_id}", response_model=dict)
async def get_chat(chat_id: str):
    """Get chat details including messages and associated documents."""
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat no encontrado")
    return chat


@router.delete("/chats/{chat_id}", response_model=dict)
async def delete_chat(chat_id: str):
    """Delete a chat session."""
    ok = chat_manager.delete_chat(chat_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Chat no encontrado")
    return {"message": f"Chat {chat_id} eliminado"}


@router.post("/chats/{chat_id}/upload", response_model=UploadResponse)
async def upload_document_to_chat(chat_id: str, file: UploadFile = File(...)):
    """Upload a PDF and associate it with a chat."""
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat no encontrado")

    start_time = time.time()

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Solo se permiten archivos PDF")

    try:
        temp_filename = f"temp_{uuid.uuid4().hex}.pdf"
        temp_path = settings.UPLOAD_DIR / temp_filename

        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        doc_id, processed_docs = document_processor.process_pdf(temp_path)

        if not vector_store_manager.document_exists(doc_id):
            vector_store_manager.create_vector_store(doc_id, processed_docs, file.filename)

        final_path = settings.UPLOAD_DIR / f"{doc_id}_{file.filename}"

        if final_path.exists():
            final_path.unlink()

        temp_path.rename(final_path)

        chat_manager.add_document_to_chat(chat_id, doc_id)

        processing_time = time.time() - start_time

        return UploadResponse(
            message="Documento cargado y asociado al chat",
            document_id=doc_id,
            filename=file.filename,
            chunks_created=len(processed_docs),
            processing_time=processing_time
        )

    except Exception as e:
        if "temp_path" in locals() and temp_path.exists():
            temp_path.unlink()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/chats/{chat_id}/query", response_model=QueryResponse)
async def query_chat(chat_id: str, request: QueryRequest):
    """Query the documents associated with a chat."""
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat no encontrado")

    doc_ids = chat_manager.get_documents_for_chat(chat_id)
    if not doc_ids:
        raise HTTPException(status_code=400, detail="No hay documentos asociados al chat")

    start_time = time.time()

    try:
        # ⚡ Usamos FAISS combinado por chat (solo se construye una vez)
        vector_store = vector_store_manager.get_or_create_chat_vector_store(chat_id, doc_ids)

        if vector_store is None:
            raise HTTPException(status_code=500, detail="Error cargando FAISS del chat")

        retriever = vector_store.as_retriever(search_kwargs={"k": 2})
        qa = get_qa_chain(retriever)

        result = qa.invoke({"query": request.question})
        answer = result.get("result", "")
        source_docs = result.get("source_documents", [])

        sources = []
        for doc in source_docs:
            if hasattr(doc, "metadata") and "source" in doc.metadata:
                sources.append(Path(doc.metadata["source"]).name)

        processing_time = time.time() - start_time

        chat_manager.add_message(chat_id, {"type": "user", "text": request.question})
        chat_manager.add_message(chat_id, {"type": "ai", "text": answer})

        return QueryResponse(
            answer=answer,
            sources=list(set(sources)),
            doc_count=len(doc_ids),
            processing_time=processing_time
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/chats/{chat_id}/documents/{doc_id}", response_model=dict)
async def delete_chat_document(chat_id: str, doc_id: str):
    """Delete a document completely (PDF + FAISS + metadata) and remove it from the chat."""
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat no encontrado")

    doc_ids = chat_manager.get_documents_for_chat(chat_id)
    if doc_id not in doc_ids:
        raise HTTPException(status_code=404, detail="Documento no está asociado a este chat")

    try:
        vector_store_manager.delete_vector_store(doc_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"No se pudo eliminar FAISS: {e}")

    try:
        for file_path in settings.UPLOAD_DIR.glob(f"{doc_id}_*"):
            file_path.unlink()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"No se pudo eliminar archivo PDF: {e}")

    chat_manager.remove_document_from_chat(chat_id, doc_id)

    return {"message": f"Documento {doc_id} eliminado completamente."}


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    try:
        documents = vector_store_manager.list_documents()

        return HealthResponse(
            status="healthy",
            features={
                "documents_loaded": len(documents),
                "vector_store": "FAISS",
                "embeddings": settings.EMBEDDING_MODEL,
                "llm_model": settings.DEFAULT_MODEL,
                "storage_dirs": {
                    "uploads": str(settings.UPLOAD_DIR),
                    "vector_dbs": str(settings.VECTOR_DB_DIR),
                    "cache": str(settings.CACHE_DIR)
                }
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Health check failed: {str(e)}")