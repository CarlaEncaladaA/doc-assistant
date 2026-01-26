# src/services/documents_service.py
import os
import shutil
import uuid
import logging
from pathlib import Path
from typing import Dict, Any, List

from fastapi import UploadFile
from langchain.schema import Document

from ..core import settings, DocumentProcessor, VectorStoreManager
from ..core.chat_manager import chat_manager

# Configure logging
logger = logging.getLogger(__name__)


class DocumentsService:
    def __init__(self):
        self.processor = DocumentProcessor()
        self.vector_store_manager = VectorStoreManager()
        self.chat_manager = chat_manager

        # carpeta física donde guardas PDFs
        self.upload_dir = settings.UPLOAD_DIR
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    async def save_upload(self, file: UploadFile, doc_id: str) -> Path:
        """
        Guarda el PDF físicamente en uploads/{doc_id}.pdf
        Devuelve un Path (NO string).
        """
        try:
            pdf_path = self.upload_dir / f"{doc_id}.pdf"
            logger.info(f"Saving uploaded file to {pdf_path}")
            
            with open(pdf_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
            
            logger.info(f"Successfully saved file: {file.filename} as {doc_id}.pdf")
            return pdf_path
            
        except Exception as e:
            logger.error(f"Error saving upload {file.filename}: {e}")
            raise

    def process_and_attach_to_chat(
        self,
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

            logger.info(f"Starting background processing for doc_id={doc_id}, chat_id={chat_id}")
            
            status_dict[doc_id]["status"] = "processing"
            status_dict[doc_id]["detail"] = "Procesando PDF y creando embeddings..."

            returned_id, chunks = self.processor.process_pdf(pdf_path, doc_id=doc_id)

            num_new_chunks = len(chunks)
            logger.info(f"PDF processed: {num_new_chunks} chunks created for {filename}")

            # --------------------------------------------------
            # 1) Verificar límites de PDFs / chunks por chat
            # --------------------------------------------------
            existing_doc_ids = self.chat_manager.get_documents_for_chat(chat_id) or []
            is_new_doc_for_chat = doc_id not in existing_doc_ids

            # Sumar chunks de documentos ya asociados al chat
            total_existing_chunks = 0
            for existing_id in existing_doc_ids:
                meta = self.vector_store_manager.get_document_metadata(existing_id)
                if meta:
                    total_existing_chunks += int(meta.get("num_chunks", 0))

            projected_chunks = total_existing_chunks + (num_new_chunks if is_new_doc_for_chat else 0)
            projected_docs = len(existing_doc_ids) + (1 if is_new_doc_for_chat else 0)

            # ✅ Si el chat está en modo "carpeta conectada", permite más PDFs
            chat = self.chat_manager.get_chat(chat_id) or {}
            is_folder_mode = bool(chat.get("folder_path"))
            max_docs = settings.MAX_PDFS_PER_FOLDER if is_folder_mode else settings.MAX_PDFS_PER_CHAT
            max_chunks = settings.MAX_CHUNKS_PER_CHAT

            if projected_docs > max_docs or projected_chunks > max_chunks:
                logger.warning(f"Document limits exceeded for chat {chat_id}")
                status_dict[doc_id]["status"] = "error"
                status_dict[doc_id]["detail"] = (
                    f"Este chat ya alcanzó el límite de documentos "
                    f"({max_docs}) o de chunks "
                    f"({max_chunks}). "
                    "Crea un nuevo chat o reduce el tamaño de la colección."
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
            already_indexed = self.vector_store_manager.document_exists(doc_id)
            if not already_indexed:
                logger.info(f"Creating new vector store for doc_id={doc_id}")
                self.vector_store_manager.create_vector_store(doc_id, chunks, filename)
            else:
                logger.info(f"Vector store already exists for doc_id={doc_id}, skipping creation")

            # Guardar archivo final con formato esperado
            final_path = self.upload_dir / f"{doc_id}_{filename}"
            try:
                if pdf_path.exists():
                    pdf_path.rename(final_path)
                    logger.debug(f"Renamed {pdf_path} to {final_path}")
            except Exception as e:
                logger.warning(f"Error renaming file: {e}")
                pass

            # --------------------------------------------------
            # 3) Asociar documento al chat
            # --------------------------------------------------
            if is_new_doc_for_chat:
                logger.info(f"Attaching document {doc_id} to chat {chat_id}")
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
                logger.info(f"Merging doc {doc_id} into chat store {chat_id}")
                self.vector_store_manager.merge_doc_into_chat_store(chat_id, doc_id)
            except Exception as e:
                # No romper el flujo si el cache falla
                logger.warning(f"Error merging into chat store: {e}")
                pass

            # --------------------------------------------------
            # 5) Marcar como listo
            # --------------------------------------------------
            status_dict[doc_id]["status"] = "ready"
            status_dict[doc_id]["detail"] = "Documento procesado correctamente."
            logger.info(f"Document {doc_id} successfully processed for chat {chat_id}")

        except Exception as e:
            logger.error(f"Error processing document {doc_id}: {e}", exc_info=True)
            status_dict[doc_id]["status"] = "error"
            status_dict[doc_id]["detail"] = str(e)

    def delete_document(self, doc_id: str) -> bool:
        # TODO: aquí deberías llamar a vector_store_manager.delete_document()
        # y a chat_manager.remove_document_from_all_chats(doc_id)
        return True

