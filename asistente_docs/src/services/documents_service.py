# src/services/documents_service.py
import os
import shutil
import uuid
from pathlib import Path
from typing import Dict, Any, List

from fastapi import UploadFile
from langchain.schema import Document

from ..core import settings, DocumentProcessor, VectorStoreManager
from ..core.chat_manager import ChatManager
from ..core.events import event_bus


class DocumentsService:
    def __init__(self):
        self.processor = DocumentProcessor()
        self.vector_store_manager = VectorStoreManager()
        self.chat_manager = ChatManager()

        # carpeta física donde guardas PDFs
        self.upload_dir = settings.UPLOAD_DIR
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    async def save_upload(self, file: UploadFile, doc_id: str) -> Path:
        """
        Guarda el PDF temporalmente para procesamiento.
        El archivo será eliminado después de crear embeddings.
        2026 Standard: Solo almacenar vectores, no archivos originales.
        """
        pdf_path = self.upload_dir / f"temp_{doc_id}.pdf"
        with open(pdf_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        return pdf_path

    def process_and_attach_to_chat(
        self,
        session_id: str,
        chat_id: str,
        doc_id: str,
        pdf_path: Path,
        filename: str,
        status_dict: Dict[str, Dict[str, Any]],
    ):
        """
        Se ejecuta en background:
        - procesa pdf
        - crea faiss por documento
        - conecta doc al chat en Mongo
        - actualiza status
        - actualiza índice FAISS por chat (colección)
        """
        try:
            # Asegurarnos de que sea Path aunque llegue como string
            pdf_path = Path(pdf_path)

            status_dict[doc_id]["status"] = "processing"
            status_dict[doc_id]["detail"] = "Procesando PDF y creando embeddings..."

            returned_id, chunks = self.processor.process_pdf(pdf_path, doc_id=doc_id)

            num_new_chunks = len(chunks)

            # --------------------------------------------------
            # 1) Verificar límites de PDFs / chunks por chat
            # --------------------------------------------------
            existing_doc_ids = self.chat_manager.get_documents_for_chat(chat_id) or []
            is_new_doc_for_chat = doc_id not in existing_doc_ids

            # Sumar chunks de documentos ya asociados al chat
            total_existing_chunks = 0
            for existing_id in existing_doc_ids:
                meta = self.vector_store_manager.get_document_metadata(session_id, existing_id)
                if meta:
                    total_existing_chunks += int(meta.get("num_chunks", 0))

            projected_chunks = total_existing_chunks + (num_new_chunks if is_new_doc_for_chat else 0)
            projected_docs = len(existing_doc_ids) + (1 if is_new_doc_for_chat else 0)

            if (
                projected_docs > settings.MAX_PDFS_PER_CHAT
                or projected_chunks > settings.MAX_CHUNKS_PER_CHAT
            ):
                status_dict[doc_id]["status"] = "error"
                status_dict[doc_id]["detail"] = (
                    f"Este chat ya alcanzó el límite de documentos "
                    f"({settings.MAX_PDFS_PER_CHAT}) o de chunks "
                    f"({settings.MAX_CHUNKS_PER_CHAT}). "
                    "Crea un nuevo chat o usa la opción 'Conectar carpeta'."
                )
                try:
                    if pdf_path.exists():
                        pdf_path.unlink()
                except Exception:
                    pass
                return

            status_dict[doc_id]["detail"] = "Generando FAISS por documento..."

            # --------------------------------------------------
            # 2) Crear FAISS individual solo si no existe
            # --------------------------------------------------
            already_indexed = self.vector_store_manager.document_exists(session_id, doc_id)
            if not already_indexed:
                self.vector_store_manager.create_vector_store(session_id, doc_id, chunks, filename)

            # --------------------------------------------------
            # 2026 Standard: DELETE PDF after creating embeddings
            # Solo mantener vector DB, no el archivo físico
            # --------------------------------------------------
            try:
                if pdf_path.exists():
                    pdf_path.unlink()  # Delete the temporary PDF
            except Exception as e:
                print(f"Warning: Could not delete temporary PDF: {e}")

            # --------------------------------------------------
            # 3) Asociar documento al chat
            # --------------------------------------------------
            if is_new_doc_for_chat:
                self.chat_manager.attach_document_to_chat(
                    chat_id=chat_id,
                    doc_id=doc_id,
                    filename=filename,
                    chunks_created=num_new_chunks,
                )

            # --------------------------------------------------
            # 4) Actualizar índice FAISS del chat (colección)
            # --------------------------------------------------
            try:
                self.vector_store_manager.merge_doc_into_chat_store(session_id, chat_id, doc_id)
            except Exception:
                # No romper el flujo si el cache falla
                pass

            # --------------------------------------------------
            # 5) Marcar como listo + notificar por SSE
            # --------------------------------------------------
            status_dict[doc_id]["status"] = "ready"
            status_dict[doc_id]["detail"] = "Documento procesado correctamente."

            try:
                event_bus.publish(
                    {
                        "type": "document_ready",
                        "event": "documents_updated",  # <- para Workspace
                        "chat_id": chat_id,
                        "doc_id": doc_id,
                        "filename": filename,
                        "chunks": num_new_chunks,
                    }
                )
            except Exception:
                pass

        except Exception as e:
            status_dict[doc_id]["status"] = "error"
            status_dict[doc_id]["detail"] = str(e)
            
            # Cleanup: Delete temporary PDF on error
            try:
                if pdf_path.exists():
                    pdf_path.unlink()
            except Exception:
                pass

    def delete_document(self, session_id: str, doc_id: str) -> bool:
        # TODO: aquí deberías llamar a vector_store_manager.delete_document()
        # y a chat_manager.remove_document_from_all_chats(doc_id)
        try:
            event_bus.publish(
                {
                    "type": "document_deleted",
                    "event": "documents_updated",
                    "doc_id": doc_id,
                }
            )
        except Exception:
            pass
        try:
            self.vector_store_manager.delete_vector_store(session_id, doc_id)
        except Exception:
            pass
        return True

    def connect_chat_to_folder(self, session_id: str, chat_id: str, files: List[UploadFile]) -> Dict[str, Any]:
        """
        Conecta un chat a una 'carpeta lógica' formada por muchos PDFs.
        """
        # Filtrar solo PDFs válidos
        pdf_files = [
            f for f in files
            if f.filename and f.filename.lower().endswith(".pdf")
        ]

        total_files = len(pdf_files)

        if total_files == 0:
            return {
                "status": "error",
                "detail": "No se recibieron archivos PDF válidos.",
                "chat_id": chat_id,
            }

        if total_files > settings.MAX_PDFS_PER_FOLDER:
            return {
                "status": "error",
                "detail": (
                    f"La carpeta seleccionada contiene {total_files} PDFs, "
                    f"y el límite permitido es de {settings.MAX_PDFS_PER_FOLDER}. "
                    "Selecciona una carpeta más pequeña o divide tus documentos."
                ),
                "chat_id": chat_id,
            }

        folder_id = f"folder_{uuid.uuid4().hex}"
        folder_docs: List[Document] = []

        base_folder_dir = self.upload_dir / "folders" / folder_id
        base_folder_dir.mkdir(parents=True, exist_ok=True)

        processed_ok = 0
        processed_total = 0

        # Notificar inicio de procesamiento
        try:
            event_bus.publish({
                "type": "folder_start",
                "chat_id": chat_id,
                "folder_id": folder_id,
                "total": total_files,
            })
        except Exception:
            pass

        for file in pdf_files:
            processed_total += 1
            filename = os.path.basename(file.filename)

            # Guardar PDF en disco dentro de la carpeta lógica
            dest_path = base_folder_dir / filename
            try:
                with open(dest_path, "wb") as buffer:
                    shutil.copyfileobj(file.file, buffer)
            except Exception:
                # seguir con los demás archivos
                continue

            # Procesar PDF -> doc_id + chunks (usando Path, no str)
            try:
                doc_id, chunks = self.processor.process_pdf(dest_path)
            except Exception:
                try:
                    event_bus.publish({
                        "type": "folder_progress",
                        "chat_id": chat_id,
                        "folder_id": folder_id,
                        "processed": processed_total,
                        "ok": processed_ok,
                        "filename": filename,
                        "status": "error",
                    })
                except Exception:
                    pass
                continue

            if not doc_id:
                doc_id = dest_path.stem

            # Crear FAISS individual si no existe
            try:
                if not self.vector_store_manager.document_exists(session_id, doc_id):
                    self.vector_store_manager.create_vector_store(session_id, doc_id, chunks, filename)
            except Exception:
                try:
                    event_bus.publish({
                        "type": "folder_progress",
                        "chat_id": chat_id,
                        "folder_id": folder_id,
                        "processed": processed_total,
                        "ok": processed_ok,
                        "filename": filename,
                        "status": "error_index",
                    })
                except Exception:
                    pass
                continue

            # Documento representativo para índice de carpeta
            summary_text = " ".join(c.page_content for c in chunks[:3])
            if not summary_text:
                summary_text = f"Contenido del documento {filename}"

            folder_docs.append(
                Document(
                    page_content=summary_text[:1000],
                    metadata={
                        "doc_id": doc_id,
                        "filename": filename,
                    },
                )
            )
            processed_ok += 1

            try:
                event_bus.publish({
                    "type": "folder_progress",
                    "chat_id": chat_id,
                    "folder_id": folder_id,
                    "processed": processed_total,
                    "ok": processed_ok,
                    "filename": filename,
                    "status": "ok",
                })
            except Exception:
                pass

        if not folder_docs:
            try:
                event_bus.publish({
                    "type": "folder_error",
                    "chat_id": chat_id,
                    "folder_id": folder_id,
                    "detail": "No se pudo procesar ningún PDF de la carpeta.",
                })
            except Exception:
                pass

            return {
                "status": "error",
                "detail": "No se pudo procesar ningún PDF de la carpeta.",
                "chat_id": chat_id,
            }

        # Crear índice FAISS a nivel de documento para la carpeta
        try:
            self.vector_store_manager.create_folder_doc_index(session_id, folder_id, folder_docs)
        except Exception as e:
            try:
                event_bus.publish({
                    "type": "folder_error",
                    "chat_id": chat_id,
                    "folder_id": folder_id,
                    "detail": f"Error creando el índice de la carpeta: {e}",
                })
            except Exception:
                pass

            return {
                "status": "error",
                "detail": "Ocurrió un problema al crear el índice de la carpeta.",
                "chat_id": chat_id,
            }

        # Asociar carpeta al chat
        self.chat_manager.set_chat_folder(chat_id, folder_id)

        # Notificar carpeta conectada / terminada
        try:
            event_bus.publish({
                "type": "folder_done",
                "event": "documents_updated",  # <- para Workspace
                "chat_id": chat_id,
                "folder_id": folder_id,
                "files_processed": processed_ok,
                "total": total_files,
            })
        except Exception:
            pass

        return {
            "status": "ok",
            "chat_id": chat_id,
            "folder_id": folder_id,
            "files_processed": processed_ok,
            "total": total_files,
        }