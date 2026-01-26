# src/core/chat_manager.py
"""
Orquesta el acceso al repositorio de chats (Mongo)
- Crear / listar / obtener / eliminar chats
- Registrar mensajes
- Asociar documentos a un chat
- Eliminar un documento de todos los chats
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
import re

from .chat_repository_mongo import ChatRepositoryMongo


class ChatManager:
    def __init__(self) -> None:
        self.repo: ChatRepositoryMongo = ChatRepositoryMongo()

    # --------------------------------------------------
    # Utils
    # --------------------------------------------------
    def _now_iso_utc(self) -> str:
        return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    def _generate_untitled_title(self) -> str:
        """
        Genera:
        "Chat sin título – 1", "Chat sin título – 2", etc.
        """
        base = "Chat sin título"
        pattern = re.compile(rf"^{re.escape(base)}\s*[–-]\s*(\d+)$")

        max_num = 0
        for ch in self.list_chats():
            title = (ch.get("title") or "").strip()
            match = pattern.match(title)
            if match:
                max_num = max(max_num, int(match.group(1)))

        return f"{base} – {max_num + 1}"

    # --------------------------------------------------
    # Chats
    # --------------------------------------------------
    def create_chat(self, title: str = "Nuevo chat") -> str:
        return self.repo.create_chat(title)

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        return self.repo.get_chat(chat_id)

    def list_chats(self) -> List[Dict[str, Any]]:
        return self.repo.list_chats()

    def delete_chat(self, chat_id: str) -> bool:
        return self.repo.delete_chat(chat_id)

    def rename_chat(self, chat_id: str, title: str) -> None:
        title = (title or "").strip()
        if title:
            self.repo.update_chat_title(chat_id, title)

    # --------------------------------------------------
    # Mensajes
    # --------------------------------------------------
    def add_message(self, chat_id: str, message: Dict[str, Any]) -> None:
        chat = self.get_chat(chat_id) or {}
        messages = chat.get("messages", [])

        msg = {
            "type": message.get("type"),
            "text": message.get("text", ""),
            "ts": message.get("ts") or self._now_iso_utc(),
        }

        self.repo.add_message(chat_id, msg)

        # Auto-renombrado: primer mensaje del usuario
        if msg["type"] != "user" or messages:
            return

        current_title = (chat.get("title") or "").strip().lower()
        if current_title not in ("", "nuevo chat"):
            return

        raw = (msg["text"] or "").strip().replace("\n", " ")
        title = raw[:60] if raw else self._generate_untitled_title()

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
            "added_at": self._now_iso_utc(),
        }
        self.repo.add_document(chat_id, doc_ref)

    def get_documents_for_chat(self, chat_id: str) -> List[str]:
        return self.repo.get_documents_for_chat(chat_id)

    # --------------------------------------------------
    # Carpeta asociada al chat
    # --------------------------------------------------
    def set_chat_folder(self, chat_id: str, folder_id: str) -> bool:
        return self.repo.set_chat_folder(chat_id, folder_id)

    def get_chat_folder(self, chat_id: str) -> Optional[str]:
        return self.repo.get_chat_folder(chat_id)

    # --------------------------------------------------
    # Eliminar documentos de todos los chats
    # --------------------------------------------------
    def remove_document_from_all_chats(self, doc_id: str) -> None:
        for chat in self.list_chats():
            if cid := chat.get("id"):
                self.repo.remove_document_from_chat(cid, doc_id)
