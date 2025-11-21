# src/services/documents_service.py
import os
import shutil
from typing import Dict, Any, List
from pathlib import Path

from ..core.config import settings
from ..core.document_processor import DocumentProcessor
from ..core.vector_store import VectorStore
from ..core.chat_manager import ChatManager
from ..core.faiss_manager import FaissManager


class DocumentsService:
    def __init__(self):
        self.processor = DocumentProcessor()
        self.vector_store = VectorStore()
        self.chat_manager = ChatManager()
        self.faiss_manager = FaissManager()

        # carpeta física donde guardas PDFs
        self.upload_dir = Path(settings.DATA_DIR) / "uploads"
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    async def save_upload(self, file, doc_id: str) -> str:
        """
        Guarda PDF rápido en disco. Devuelve path.
        """
        filename = f"{doc_id}.pdf"
        file_path = self.upload_dir / filename

        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        return str(file_path)

    def list_documents(self) -> List[Dict[str, Any]]:
        """
        Devuelve metadata de documentos.
        """
        return self.vector_store.list_documents()

    def delete_document(self, doc_id: str) -> bool:
        """
        Borra documento de disco y de stores.
        """
        # 1) borrar de vector store
        ok = self.vector_store.delete_document(doc_id)

        # 2) borrar físico
        pdf_path = self.upload_dir / f"{doc_id}.pdf"
        if pdf_path.exists():
            pdf_path.unlink()

        return ok

    # ==========================================================
    # BACKGROUND TASK PRINCIPAL
    # ==========================================================
    def process_and_attach_to_chat(
        self,
        chat_id: str,
        doc_id: str,
        pdf_path: str,
        filename: str,
        status_dict: Dict[str, Any]
    ):
        """
        Esto corre en background:
        - lee PDF
        - chunks
        - embeddings
        - lo guarda en FAISS propio del doc
        - lo asocia al chat
        - merge incremental FAISS del chat
        """
        try:
            status_dict[doc_id]["detail"] = "Leyendo PDF..."
            pages_text = self.processor.load_pdf(pdf_path)

            status_dict[doc_id]["detail"] = "Creando chunks..."
            chunks = self.processor.chunk_text(pages_text)

            status_dict[doc_id]["detail"] = "Generando embeddings..."
            doc_index_path = self.vector_store.create_document_index(
                doc_id=doc_id,
                filename=filename,
                chunks=chunks
            )

            status_dict[doc_id]["detail"] = "Asociando documento al chat..."
            self.chat_manager.add_document(chat_id, doc_id)

            status_dict[doc_id]["detail"] = "Actualizando FAISS del chat..."
            # merge incremental del doc al FAISS del chat (sin reconstruir todo)
            self.faiss_manager.merge_doc_into_chat(chat_id, doc_index_path)

            status_dict[doc_id] = {
                "status": "ready",
                "filename": filename,
                "chat_id": chat_id,
                "detail": "Documento procesado. Ya puedes preguntar.",
                "doc_id": doc_id
            }

        except Exception as e:
            status_dict[doc_id] = {
                "status": "error",
                "filename": filename,
                "chat_id": chat_id,
                "detail": f"Error procesando documento: {e}",
                "doc_id": doc_id
            }