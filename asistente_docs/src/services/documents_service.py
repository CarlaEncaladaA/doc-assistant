# src/services/documents_service.py
import os
import shutil
from pathlib import Path
from typing import Dict, Any, List, Optional

from fastapi import UploadFile

from ..core import settings, DocumentProcessor, VectorStoreManager
from ..core.chat_manager import ChatManager
from ..core.events import event_bus


class DocumentsService:
    def __init__(self):
        self.processor = DocumentProcessor()
        self.vector_store_manager = VectorStoreManager()
        self.chat_manager = ChatManager()

        self.upload_dir = settings.UPLOAD_DIR
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    async def save_upload(self, file: UploadFile, doc_id: str) -> str:
        """
        Guarda el PDF físicamente en uploads/{doc_id}.pdf
        Devuelve path final.
        """
        pdf_path = self.upload_dir / f"{doc_id}.pdf"
        with open(pdf_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        return str(pdf_path)

    # ✅ ESTA ERA LA FUNCIÓN QUE TE FALTABA COMPLETA
    def process_and_attach_to_chat(
        self,
        chat_id: str,
        doc_id: str,
        pdf_path: str,
        filename: str,
        status_dict: Dict[str, Dict[str, Any]]
    ):
        """
        Se ejecuta en background:
        - procesa pdf
        - crea faiss por documento
        - conecta doc al chat en Mongo
        - actualiza status
        """
        try:
            status_dict[doc_id]["status"] = "processing"
            status_dict[doc_id]["detail"] = "Extrayendo texto y chunks..."

            # Procesar PDF (puede devolver doc_id interno, pero priorizamos el externo)
            returned_id, chunks = self.processor.process_pdf(pdf_path)

            # Si por alguna razón el processor generó otro id, lo respetamos moviendo referencias
            if returned_id and returned_id != doc_id:
                # mover status al nuevo id
                status_dict[returned_id] = status_dict.pop(doc_id)
                doc_id = returned_id

            status_dict[doc_id]["detail"] = "Generando FAISS por documento..."

            # Crear FAISS individual
            self.vector_store_manager.create_vector_store(doc_id, chunks, filename)

            # Guardar archivo final con formato esperado
            final_path = self.upload_dir / f"{doc_id}_{filename}"
            try:
                if Path(pdf_path).exists():
                    Path(pdf_path).rename(final_path)
            except Exception:
                pass

            # ✅ ASOCIAR DOCUMENTO AL CHAT EN BD
            self.chat_manager.attach_document_to_chat(
                chat_id=chat_id,
                doc_id=doc_id,
                filename=filename,
                chunks_created=len(chunks)
            )

            status_dict[doc_id]["status"] = "ready"
            status_dict[doc_id]["detail"] = "Documento procesado y asociado al chat"

            # evento SSE opcional
            try:
                event_bus.publish({
                    "type": "document_ready",
                    "chat_id": chat_id,
                    "doc_id": doc_id,
                    "filename": filename,
                    "chunks": len(chunks)
                })
            except Exception:
                pass

        except Exception as e:
            status_dict[doc_id]["status"] = "error"
            status_dict[doc_id]["detail"] = str(e)

    def delete_document(self, doc_id: str) -> bool:
        """
        Elimina faiss individual, y lo saca de chats.
        """
        try:
            self.vector_store_manager.delete_document(doc_id)
            self.chat_manager.remove_document_from_all_chats(doc_id)
            return True
        except Exception:
            return False

    def connect_chat_to_folder(self, chat_id: str, folder_path: str) -> Dict[str, Any]:
        """
        Feature futura. Mantengo placeholder.
        """
        return {
            "status": "pending",
            "detail": "Funcionalidad en desarrollo",
            "chat_id": chat_id,
            "folder_path": folder_path
        }