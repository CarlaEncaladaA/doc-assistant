# src/core/chat_manager.py
"""
Capa de servicio para gestión de chats.

Orquesta el acceso al repositorio de chats (Mongo o JSON)
y ofrece métodos de alto nivel usados por las rutas y servicios:

- Crear / listar / obtener / eliminar chats
- Registrar mensajes
- Asociar documentos a un chat
- Eliminar un documento de todos los chats
"""

from typing import Dict, Any, List, Optional
from datetime import datetime

from .chat_repository import ChatRepository
from .chat_repository_mongo import ChatRepositoryMongo
from .chat_repository_json import ChatRepositoryJSON
from .config import settings


class ChatManager:
    def __init__(self) -> None:
        """
        Si settings.CHAT_STORAGE == "json" usa almacenamiento local,
        en caso contrario usa MongoDB.
        """
        storage = getattr(settings, "CHAT_STORAGE", "mongo")
        if storage == "json":
            self.repo: ChatRepository = ChatRepositoryJSON()
        else:
            self.repo: ChatRepository = ChatRepositoryMongo()

    # --------------------------------------------------
    # Chats básicos
    # --------------------------------------------------
    def create_chat(self, title: str = "Nuevo chat") -> str:
        return self.repo.create_chat(title)

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        return self.repo.get_chat(chat_id)

    def list_chats(self) -> List[Dict[str, Any]]:
        return self.repo.list_chats()

    def delete_chat(self, chat_id: str) -> bool:
        return self.repo.delete_chat(chat_id)

    # --------------------------------------------------
    # Mensajes
    # --------------------------------------------------
    def add_message(self, chat_id: str, message: Dict[str, Any]) -> None:
        """
        Normaliza el mensaje (asegurando timestamp),
        lo guarda y, si es el primer mensaje de usuario, genera un título.
        """
        existing_chat = self.get_chat(chat_id)
        existing_messages = existing_chat.get("messages", []) if existing_chat else []

        msg = {
            "type": message.get("type"),
            "text": message.get("text", ""),
            "ts": message.get("ts") or datetime.utcnow().isoformat(),
        }
        self.repo.add_message(chat_id, msg)

        # TÍTULO AUTOMÁTICO: primer mensaje de usuario
        if msg["type"] == "user" and len(existing_messages) == 0:
            raw = (msg["text"] or "").strip().replace("\n", " ")
            if raw:
                title = raw[:60]
            else:
                title = "Chat sin título"

            self.repo.update_chat_title(chat_id, title)

    # --------------------------------------------------
    # Documentos asociados
    # --------------------------------------------------
    def attach_document_to_chat(
        self,
        chat_id: str,
        doc_id: str,
        filename: str,
        chunks_created: int = 0,
    ) -> None:
        doc_ref = {
            "id": doc_id,
            "filename": filename,
            "chunks": chunks_created,
            "added_at": datetime.utcnow().isoformat(),
        }
        self.repo.add_document(chat_id, doc_ref)

    def get_documents_for_chat(self, chat_id: str) -> List[str]:
        return self.repo.get_documents_for_chat(chat_id)
    
        # --------------------------------------------------
    # Carpeta asociada al chat (servidor de PDFs)
    # --------------------------------------------------
    def set_chat_folder(self, chat_id: str, folder_id: str) -> bool:
        """
        Asocia un identificador de carpeta lógica (folder_id) al chat.
        Internamente se guarda en el campo 'folder_path' del documento del chat.
        """
        return self.repo.set_chat_folder(chat_id, folder_id)

    def get_chat_folder(self, chat_id: str) -> Optional[str]:
        """
        Devuelve el identificador de carpeta asociada al chat, si existe.
        """
        return self.repo.get_chat_folder(chat_id)

    # --------------------------------------------------
    # Eliminar documentos de todos los chats
    # --------------------------------------------------
    def remove_document_from_all_chats(self, doc_id: str) -> None:
        chats = self.list_chats()
        for chat in chats:
            cid = chat.get("id")
            if cid:
                self.repo.remove_document_from_chat(cid, doc_id)