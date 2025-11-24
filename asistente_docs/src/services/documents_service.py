# src/services/documents_service.py
import shutil
import asyncio
from typing import Dict, Any, List
from pathlib import Path

from ..core.config import settings
from ..core.document_processor import DocumentProcessor
from ..core.vector_store import VectorStoreManager
from ..core.chat_manager import ChatManager
from ..core.global_faiss_manager import GlobalFaissManager
from ..core.events import event_bus


class DocumentsService:
    """
    Servicio principal de documentos:
    - Guardar uploads
    - Procesar PDFs en background
    - FAISS por documento
    - FAISS global incremental
    - Asociación documento ↔ chat
    - FAISS por chat incremental
    """

    def __init__(self):
        self.processor = DocumentProcessor()
        self.vector_store = VectorStoreManager()
        self.chat_manager = ChatManager()
        self.global_faiss = GlobalFaissManager()

        self.upload_dir = Path(settings.UPLOAD_DIR)
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    # ----------------------------------------------------------------------
    async def save_upload(self, file, doc_id: str) -> str:
        """Guarda el PDF del upload de chat."""
        file_path = self.upload_dir / f"{doc_id}.pdf"
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        return str(file_path)

    # ----------------------------------------------------------------------
    def list_documents(self) -> List[Dict[str, Any]]:
        return self.vector_store.list_documents()

    # ----------------------------------------------------------------------
    def _publish_event_safe(self, event: Dict[str, Any]) -> None:
        """Publica evento sin romper el loop de FastAPI."""
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(event_bus.publish(event))
        except RuntimeError:
            # no hay loop activo (caso raro)
            asyncio.run(event_bus.publish(event))
        except Exception:
            pass

    # ----------------------------------------------------------------------
    def _rebuild_global_faiss(self) -> None:
        """Reconstruye FAISS global desde los documentos restantes."""
        try:
            docs = self.vector_store.list_documents()
            stores = []
            for d in docs:
                doc_id = d["id"]
                store = self.vector_store.load_vector_store(doc_id)
                if store is not None:
                    stores.append(store)

            if not stores:
                # limpiar RAM y disco global si no hay documentos
                self.global_faiss._cache = None
                try:
                    import shutil as _sh
                    if self.global_faiss.global_path.exists():
                        _sh.rmtree(self.global_faiss.global_path)
                        self.global_faiss.global_path.mkdir(parents=True, exist_ok=True)
                except Exception:
                    pass
                return

            self.global_faiss.rebuild_from_docs(stores)
        except Exception:
            pass

    # ----------------------------------------------------------------------
    def delete_document(self, doc_id: str) -> bool:
        ok = self.vector_store.delete_vector_store(doc_id)

        # borrar pdf físico guardado por el upload de chat
        pdf_path = self.upload_dir / f"{doc_id}.pdf"
        if pdf_path.exists():
            try:
                pdf_path.unlink()
            except Exception:
                pass

        # sincronizar FAISS global (RF4.2 + borrado)
        self._rebuild_global_faiss()

        # notificar borrado + actualización global
        self._publish_event_safe({"event": "pdf_deleted", "doc_id": doc_id})
        self._publish_event_safe({"event": "faiss_updated", "scope": "global"})

        return ok

    # ----------------------------------------------------------------------
    def process_and_attach_to_chat(
        self,
        chat_id: str,
        doc_id: str,
        pdf_path: str,
        filename: str,
        status_dict: Dict[str, Any],
    ):
        """
        Background final:
        1) Procesa PDF (chunking)
        2) FAISS por documento
        3) FAISS global (merge incremental)
        4) Asociar documento al chat
        5) FAISS del chat (merge incremental)
        """
        try:
            # 1) leer PDF
            status_dict[doc_id]["detail"] = "Leyendo PDF..."
            real_doc_id, chunks = self.processor.process_pdf(Path(pdf_path))

            if real_doc_id != doc_id:
                doc_id = real_doc_id

            # asegurar clave en status
            status_dict.setdefault(doc_id, status_dict.get(real_doc_id, {}))

            # 2) crear FAISS por doc
            status_dict[doc_id]["detail"] = "Generando embeddings..."
            doc_store = self.vector_store.create_vector_store(
                doc_id=doc_id, documents=chunks, filename=filename
            )

            # 3) merge a FAISS global
            status_dict[doc_id]["detail"] = "Actualizando FAISS global..."
            global_store = self.global_faiss.load()
            if global_store is None:
                self.global_faiss.save(doc_store)
            else:
                global_store.merge_from(doc_store)
                self.global_faiss.save(global_store)

            # 4) vincular doc→chat  ✅ (ANTES FALLABA)
            status_dict[doc_id]["detail"] = "Asociando documento al chat..."
            self.chat_manager.add_document_to_chat(chat_id, doc_id)

            # 5) merge incremental en FAISS del chat
            status_dict[doc_id]["detail"] = "Actualizando FAISS del chat..."
            self.vector_store.merge_doc_into_chat_store(chat_id, doc_id)

            # eventos SSE
            self._publish_event_safe(
                {"event": "pdf_added", "doc_id": doc_id, "filename": filename}
            )
            self._publish_event_safe({"event": "faiss_updated", "scope": "global"})

            # Final
            status_dict[doc_id] = {
                "status": "ready",
                "filename": filename,
                "chat_id": chat_id,
                "detail": "Documento procesado. Ya puedes preguntar.",
                "doc_id": doc_id,
            }

        except Exception as e:
            status_dict[doc_id] = {
                "status": "error",
                "filename": filename,
                "chat_id": chat_id,
                "detail": f"Error procesando documento: {e}",
                "doc_id": doc_id,
            }

    # ----------------------------------------------------------------------
    def connect_chat_to_folder(self, chat_id: str, folder_path: str) -> Dict[str, Any]:
        """Por ahora solo registra la carpeta (RF6 fase futura)."""
        folder = Path(folder_path)
        if not folder.exists() or not folder.is_dir():
            return {"status": "error", "detail": f"La carpeta no existe: {folder_path}"}

        self.chat_manager.set_chat_folder(chat_id, folder_path)

        self._publish_event_safe(
            {"event": "folder_connected", "chat_id": chat_id, "folder": folder_path}
        )

        return {
            "status": "registered",
            "chat_id": chat_id,
            "folder": str(folder_path),
            "detail": "Carpeta registrada. Funcionalidad completa en próximas fases.",
        }