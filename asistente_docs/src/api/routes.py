"""API route handlers for the Document Assistant."""

import asyncio
import json
import time
import uuid
from pathlib import Path
from typing import List, Dict, Any, Optional

from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks, Query, Form
from fastapi.responses import StreamingResponse
from langchain.prompts import PromptTemplate

from ..core import DocumentProcessor
from ..models import (
    UploadResponse,
    DocumentInfo,
    HealthResponse
)
from ..core.chat_manager import chat_manager
from ..services.documents_service import DocumentsService
from ..core.config import settings
from ..core.vector_store import VectorStoreManager
from ..models.schemas import QueryRequest, QueryResponse
from ..models.llm import LocalAPILLM
from src.utils.llm_fallback import build_answer_without_llm

# Custom RAG prompt template - ensures context from PDFs is used
RAG_PROMPT_TEMPLATE = """Eres un asistente experto que responde preguntas ÚNICAMENTE basándose en los documentos PDF proporcionados.

INSTRUCCIONES IMPORTANTES:
1. Usa SOLO la información del contexto de los documentos a continuación
2. Si el contexto no contiene información suficiente para responder, di claramente "No encuentro esa información en los documentos cargados"
3. Responde en español latino neutro
4. Sé conciso y claro
5. No inventes información que no esté en el contexto
6. No uses formato markdown (sin asteriscos, títulos, ni código)
7. No resumas el documento completo a menos que se pida explícitamente "resumir" o "resumen"
8. Si la pregunta es sobre el contenido general del documento, proporciona información específica, no un resumen completo

CONTEXTO DE LOS DOCUMENTOS PDF:
{context}

PREGUNTA DEL USUARIO: {question}

RESPUESTA (basada únicamente en el contexto):"""

RAG_PROMPT = PromptTemplate(
    template=RAG_PROMPT_TEMPLATE,
    input_variables=["context", "question"]
)

# Global instances
document_processor = DocumentProcessor()
vector_store_manager = VectorStoreManager()
llm = LocalAPILLM()
documents_service = DocumentsService()

router = APIRouter()

# Estado en memoria para uploads async
DOC_STATUS: Dict[str, Dict[str, Any]] = {}

# ============================================================
# WORKSPACE EVENTS (SSE)
# ============================================================
# El frontend (ConnectFolderModal) se suscribe a este stream para
# mostrar progreso en tiempo real durante procesos largos.
_WORKSPACE_SUBSCRIBERS: List[asyncio.Queue] = []


def _broadcast_workspace_event(event: Dict[str, Any]) -> None:
    """Envía un evento SSE a todos los suscriptores activos."""
    dead: List[asyncio.Queue] = []
    for q in _WORKSPACE_SUBSCRIBERS:
        try:
            q.put_nowait(event)
        except Exception:
            dead.append(q)
    for q in dead:
        try:
            _WORKSPACE_SUBSCRIBERS.remove(q)
        except Exception:
            pass


@router.get("/events/workspace")
async def workspace_events():
    """Stream SSE para eventos del workspace (progreso, logs, etc.)."""
    q: asyncio.Queue = asyncio.Queue()
    _WORKSPACE_SUBSCRIBERS.append(q)

    async def gen():
        try:
            # Mensaje inicial para que el navegador abra el stream
            yield f"data: {json.dumps({'type': 'hello'})}\n\n"
            while True:
                evt = await q.get()
                yield f"data: {json.dumps(evt)}\n\n"
        except asyncio.CancelledError:
            # el cliente cerró la conexión
            return
        finally:
            try:
                _WORKSPACE_SUBSCRIBERS.remove(q)
            except Exception:
                pass

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
        },
    )

# ============================================================
# WORKSPACE EVENTS (SSE) - usado por "Conectar carpeta" UI
# ============================================================
_WORKSPACE_SUBSCRIBERS: List[asyncio.Queue] = []


def _broadcast_workspace_event(event: Dict[str, Any]) -> None:
    """Envía un evento SSE a todos los clientes conectados."""
    for q in list(_WORKSPACE_SUBSCRIBERS):
        try:
            q.put_nowait(event)
        except Exception:
            continue


@router.get("/events/workspace")
async def workspace_events():
    """Canal SSE para eventos de progreso en tareas pesadas (p.ej. carpeta)."""
    q: asyncio.Queue = asyncio.Queue()
    _WORKSPACE_SUBSCRIBERS.append(q)

    async def gen():
        try:
            # "handshake" para que el EventSource se conecte rápido
            yield f"data: {json.dumps({'type': 'connected'})}\n\n"
            while True:
                event = await q.get()
                yield f"data: {json.dumps(event)}\n\n"
        finally:
            if q in _WORKSPACE_SUBSCRIBERS:
                _WORKSPACE_SUBSCRIBERS.remove(q)

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Cache-Control",
        },
    )

@router.get("/")
async def root():
    return {"message": "Asistente de Documentos API funcionando ✅"}

# ============================================================
# DOCUMENTS


@router.get("/documents", response_model=List[DocumentInfo])
async def list_documents():
    docs = vector_store_manager.list_documents()
    return [DocumentInfo(**d) for d in docs]


# 🔹 NUEVO: Endpoint para servir el PDF físico por doc_id
@router.get("/files/{doc_id}")
async def get_document_file(doc_id: str, download: bool = Query(False)):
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

    disposition = "attachment" if download else "inline"

    # Devolver el archivo como PDF
    return StreamingResponse(
        open(pdf_path, "rb"),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disposition}; filename="{pdf_path.name}"'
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
async def create_chat(payload: Optional[Dict[str, Any]] = None):
    """
    Crea un chat.

    - Si el frontend envía { "title": "..." } o { "name": "..." },
        se usa ese valor como nombre inicial del chat.
    - Si no envía nada, se usa "Nuevo chat" como título genérico
        y luego ChatManager.add_message se encargará de auto-nombrarlo
        cuando el usuario escriba por primera vez.
    """
    title: Optional[str] = None
    if payload:
        title = payload.get("title") or payload.get("name")

    if title:
        title = title.strip()

    if not title:
        title = "Nuevo chat"

    chat_id = chat_manager.create_chat(title)
    # devolvemos también el título por comodidad del frontend
    return {"chat_id": chat_id, "title": title}


@router.get("/chats", response_model=list)
async def list_chats():
    return chat_manager.list_chats()


@router.get("/chats/{chat_id}", response_model=dict)
async def get_chat(chat_id: str):
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat no encontrado")
    return chat


@router.patch("/chats/{chat_id}", response_model=dict)
async def rename_chat(chat_id: str, payload: Dict[str, Any]):
    """
    Renombra un chat existente.

    Espera:
        - { "title": "Nuevo nombre" }
        o
        - { "name": "Nuevo nombre" }
    """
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

    # ✅ UX: si el usuario sube un PDF antes de escribir, el chat debe volverse visible
    chat_manager.activate_chat(chat_id)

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
# CONNECT FOLDER (upload múltiple + progreso por SSE)
# ============================================================
@router.post("/chats/{chat_id}/connect-folder")
async def connect_folder(
    chat_id: str,
    files: List[UploadFile] = File(...),
    folderName: Optional[str] = Form(None),
):
    """
    Conecta una "carpeta" a un chat subiendo múltiples PDFs.

    Nota: desde un navegador no se puede enviar una ruta real del filesystem
    del cliente, así que interpretamos "carpeta" como *batch upload*.
    """
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat no encontrado")

    if not files:
        raise HTTPException(status_code=400, detail="No se recibieron archivos")

    # Límite de seguridad
    if len(files) > getattr(settings, "MAX_PDFS_PER_FOLDER", 80):
        raise HTTPException(
            status_code=400,
            detail=f"Máximo {settings.MAX_PDFS_PER_FOLDER} PDFs por carpeta.",
        )

    # Marcar el chat como visible en cuanto el usuario interactúa (aunque no haya mensaje)
    chat_manager.activate_chat(chat_id)

    # Guardar un folder_id lógico
    folder_id = str(uuid.uuid4())
    chat_manager.set_chat_folder(chat_id, folder_id)

    name = (folderName or "Carpeta").strip() or "Carpeta"
    _broadcast_workspace_event({
        "type": "folder_start",
        "chatId": chat_id,
        "folderId": folder_id,
        "folderName": name,
        "total": len(files),
    })

    processed = 0
    errors: List[str] = []

    for idx, f in enumerate(files, start=1):
        filename = f.filename or f"archivo_{idx}.pdf"
        if not filename.lower().endswith(".pdf"):
            errors.append(f"{filename}: no es PDF")
            _broadcast_workspace_event({
                "type": "folder_progress",
                "chatId": chat_id,
                "folderId": folder_id,
                "current": idx,
                "total": len(files),
                "status": "skipped",
                "filename": filename,
            })
            continue

        doc_id = str(uuid.uuid4())
        try:
            saved_path = await documents_service.save_upload(f, doc_id)

            # Registrar estado para que el frontend pueda ver progreso si lo desea
            DOC_STATUS[doc_id] = {
                "status": "processing",
                "filename": filename,
                "chat_id": chat_id,
                "detail": "Documento recibido. Procesando..."
            }

            documents_service.process_and_attach_to_chat(
                chat_id=chat_id,
                doc_id=doc_id,
                pdf_path=saved_path,
                filename=filename,
                status_dict=DOC_STATUS,
            )

            processed += 1
            _broadcast_workspace_event({
                "type": "folder_progress",
                "chatId": chat_id,
                "folderId": folder_id,
                "current": idx,
                "total": len(files),
                "status": "ok",
                "filename": filename,
            })
        except Exception as e:
            errors.append(f"{filename}: {e}")
            _broadcast_workspace_event({
                "type": "folder_progress",
                "chatId": chat_id,
                "folderId": folder_id,
                "current": idx,
                "total": len(files),
                "status": "error",
                "filename": filename,
                "error": str(e),
            })

    _broadcast_workspace_event({
        "type": "folder_done",
        "chatId": chat_id,
        "folderId": folder_id,
        "total": len(files),
        "processed": processed,
        "errors": len(errors),
    })

    return {
        "status": "ok",
        "chat_id": chat_id,
        "folder_id": folder_id,
        "folder_name": name,
        "files_total": len(files),
        "files_processed": processed,
        "errors": errors[:25],
    }


# STATUS DOCUMENTO ASYNC
# ============================================================
@router.get("/documents/{doc_id}/status")
def document_status(doc_id: str):
    data = DOC_STATUS.get(doc_id)
    if not data:
        # fallback: si el documento ya existe en la lista real, está listo
        docs = vector_store_manager.list_documents()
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
async def query_chat(chat_id: str, request: QueryRequest):
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat no encontrado")

    start_time = time.time()

    # ✅ Guardar SIEMPRE el mensaje del usuario al inicio
    chat_manager.add_message(chat_id, {"type": "user", "text": request.question})

    # ¿El chat tiene carpeta conectada?
    folder_id = chat.get("folder_path")  # aquí guardamos folder_id

    try:
        # ------------------------------------------------------
        # MODO 1: Chat conectado a carpeta (servidor de 200–1000 PDFs)
        # ------------------------------------------------------
        if folder_id:
            # ✅ IMPROVED: Use chat's combined store directly instead of folder index
            # All documents are already merged into the chat store during upload
            doc_ids = chat_manager.get_documents_for_chat(chat_id) or []
            
            if not doc_ids:
                chat_manager.add_message(chat_id, {
                    "type": "system",
                    "text": "La carpeta conectada aún no tiene documentos listos. Sube PDFs o espera a que termine el procesamiento."
                })
                raise HTTPException(
                    status_code=400,
                    detail="La carpeta conectada aún no tiene documentos listos.",
                )

            # Use chat's combined vector store (all PDFs vectorized and merged)
            vector_store = vector_store_manager.get_or_create_chat_vector_store(chat_id, doc_ids)
            if vector_store is None:
                chat_manager.add_message(chat_id, {
                    "type": "error",
                    "text": "Error creando FAISS combinado para la carpeta."
                })
                raise HTTPException(
                    status_code=500,
                    detail="Error creando FAISS combinado para la carpeta.",
                )

        # ------------------------------------------------------
        # MODO 2: Chat normal con 'Cargar PDF' (colección pequeña/mediana)
        # ------------------------------------------------------
        else:
            req_doc_ids = getattr(request, "doc_ids", None)
            doc_ids = req_doc_ids if req_doc_ids else chat_manager.get_documents_for_chat(chat_id)

            if not doc_ids:
                # ✅ NUEVO: si hay docs en "processing" para este chat, NO devuelvas 400
                processing = [
                    d for d in DOC_STATUS.values()
                    if d.get("chat_id") == chat_id and d.get("status") == "processing"
                ]

                if processing:
                    msg = f"Hay {len(processing)} documento(s) procesándose. Intenta de nuevo en unos segundos."
                    # Guarda como system (no como error) para no “ensuciar” el chat
                    chat_manager.add_message(chat_id, {"type": "system", "text": msg})

                    return QueryResponse(
                        answer=msg,
                        sources=[],
                        doc_count=0,
                        processing_time=time.time() - start_time,
                    )

                # ✅ Si de verdad no hay docs y tampoco hay procesamiento, ahí sí es error
                chat_manager.add_message(chat_id, {
                    "type": "error",
                    "text": "No hay documentos asociados a este chat."
                })
                raise HTTPException(status_code=400, detail="No hay documentos asociados a este chat.")

            vector_store = vector_store_manager.get_or_create_chat_vector_store(chat_id, doc_ids)
            if vector_store is None:
                # ✅ Persistir error
                chat_manager.add_message(chat_id, {
                    "type": "error",
                    "text": "Error cargando FAISS del chat."
                })
                raise HTTPException(
                    status_code=500,
                    detail="Error cargando FAISS del chat.",
                )

        # ------------------------------------------------------
        # Construir QA chain y responder
        # ------------------------------------------------------
        # Increased k from 2 to 5 for better context retrieval
        retriever = vector_store.as_retriever(search_kwargs={"k": 5})

        # Get relevant documents
        source_docs = retriever.get_relevant_documents(request.question)
        
        # -------- fuentes ----------  
        sources = []
        for s in source_docs:
            src = s.metadata.get("source", None)
            if src:
                sources.append(Path(src).name)

        # ✅ MODO SIN LLM (Ollama apagado)
        if not getattr(settings, "LLM_ENABLED", True):
            answer = build_answer_without_llm(request.question, source_docs, max_snippets=2)
            # ✅ Guardar respuesta IA
            chat_manager.add_message(chat_id, {"type": "ai", "text": answer})
            return QueryResponse(
                answer=answer,
                sources=list(set(sources)),
                doc_count=len(doc_ids),
                processing_time=time.time() - start_time,
            )

        # ✅ MODO CON LLM
        # Format context for RAG
        context = "\n\n".join([doc.page_content for doc in source_docs])
        rag_prompt = RAG_PROMPT.format(context=context, question=request.question)

        if request.stream:
            # Streaming response
            async def stream_generator():
                full_answer = ""
                try:
                    for chunk in llm.stream_response(rag_prompt):
                        full_answer += chunk
                        # Send chunk as SSE
                        yield f"data: {json.dumps({'chunk': chunk})}\n\n"
                    
                    # Send completion
                    yield f"data: {json.dumps({'done': True, 'sources': list(set(sources)), 'doc_count': len(doc_ids), 'processing_time': time.time() - start_time})}\n\n"
                except asyncio.CancelledError:
                    # Cliente cerró la conexión. No enviamos nada extra.
                    raise
                except Exception as e:
                    # En vez de mandar un evento 'error' (que el frontend pinta en rojo),
                    # devolvemos el mensaje como parte del stream y cerramos con 'done'.
                    err_msg = f"❌ Error: {str(e)}"
                    full_answer += err_msg
                    yield f"data: {json.dumps({'chunk': err_msg})}\n\n"
                    yield f"data: {json.dumps({'done': True, 'sources': list(set(sources)), 'doc_count': len(doc_ids), 'processing_time': time.time() - start_time})}\n\n"
                finally:
                    # Save the complete answer
                    chat_manager.add_message(chat_id, {"type": "ai", "text": full_answer})

            return StreamingResponse(
                stream_generator(),
                media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                    "Access-Control-Allow-Origin": "*",
                    "Access-Control-Allow-Headers": "Cache-Control",
                },
            )
        else:
            # Non-streaming response
            answer = ""
            for chunk in llm.stream_response(rag_prompt):
                answer += chunk
            
            # ✅ Guardar respuesta IA
            chat_manager.add_message(chat_id, {"type": "ai", "text": answer})

            return QueryResponse(
                answer=answer,
                sources=list(set(sources)),
                doc_count=len(doc_ids),
                processing_time=time.time() - start_time,
            )
    except HTTPException as he:
        # ✅ No conviertas errores 4xx en 500. Solo registra.
        msg_type = "error" if he.status_code >= 500 else "system"
        chat_manager.add_message(chat_id, {"type": msg_type, "text": str(he.detail)})
        raise
    except Exception as e:
        # ✅ Guardar error inesperado
        chat_manager.add_message(chat_id, {"type": "error", "text": str(e)})
        raise HTTPException(status_code=500, detail=str(e))
    
# ============================================================
# HEALTH CHECK
# ============================================================
@router.get("/health", response_model=HealthResponse)
async def health_check():
    return HealthResponse(status="ok")


# ============================================================
# GET CHAT DOCUMENTS (for UI to display associated PDFs)
# ============================================================
@router.get("/chats/{chat_id}/documents")
async def get_chat_documents(chat_id: str):
    """
    Retorna todos los documentos asociados a un chat específico.
    Útil para mostrar en la UI qué PDFs están cargados.
    """
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat no encontrado")
    
    # Return the documents directly from the chat
    documents = chat.get("documents", [])
    
    return {
        "chat_id": chat_id,
        "total_documents": len(documents),
        "documents": documents,
        "folder_id": chat.get("folder_path"),
    }