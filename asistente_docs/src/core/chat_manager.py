# src/core/chat_manager.py
"""
Orquesta el acceso al repositorio de chats (Mongo)

✅ FIXED BUGS:
- Bug #1: Ahora pasa 'sources' al repositorio para guardarlas
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
import shutil
from pathlib import Path
from .config import settings

from .chat_repository_mongo import ChatRepositoryMongo


class ChatManager:
    def __init__(self) -> None:
        self.repo: ChatRepositoryMongo = ChatRepositoryMongo()

    def _now_iso_utc(self) -> str:
        return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    def create_chat(self, title: str = "Nuevo chat") -> str:
        return self.repo.create_chat(title)

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        return self.repo.get_chat(chat_id)

    def list_chats(self) -> List[Dict[str, Any]]:
        return self.repo.list_chats()

    def delete_chat(self, chat_id: str) -> bool:
        deleted = self.repo.delete_chat(chat_id)
        if not deleted:
            return False
        
        try:
            vector_dir = settings.VECTOR_DB_DIR / "chats" / chat_id
            if vector_dir.exists():
                shutil.rmtree(vector_dir)
        except Exception as e:
            print(f"Warning: Failed to delete vector directory for {chat_id}: {e}")
        
        try:
            upload_dir = settings.UPLOAD_DIR / "chats" / chat_id
            if upload_dir.exists():
                shutil.rmtree(upload_dir)
        except Exception as e:
            print(f"Warning: Failed to delete upload directory for {chat_id}: {e}")
        
        return True

    def rename_chat(self, chat_id: str, title: str) -> None:
        title = (title or "").strip()
        if title:
            self.repo.update_chat_title(chat_id, title)

    def add_message(self, chat_id: str, message: Dict[str, Any]) -> None:
        print(f"ChatManager.add_message called for chat {chat_id}, type: {message.get('type')}")
        chat = self.get_chat(chat_id) or {}
        messages = chat.get("messages", [])

        msg = {
            "type": message.get("type"),
            "text": message.get("text", ""),
            "ts": message.get("ts") or self._now_iso_utc(),
        }

        print(f"Saving message: {msg}")
        self.repo.add_message(chat_id, msg)
        print("Message saved to repository")

        # Auto-renombrado: primer mensaje del usuario
        if msg["type"] != "user" or messages:
            return

        current_title = (chat.get("title") or "").strip().lower()
        if current_title not in ("", "nuevo chat"):
            return

        raw = (msg["text"] or "").strip().replace("\n", " ")
        title = raw[:60] if raw else "Chat sin título"

        self.repo.update_chat_title(chat_id, title)

    def update_last_message(self, chat_id: str, ai_text: str, sources: List[str] = None) -> None:
        """
        ✅ FIX Bug #1: Ahora acepta 'sources' y las pasa al repositorio
        """
        print(f"ChatManager.update_last_message called for chat {chat_id}")
        self.repo.update_last_message(chat_id, ai_text, sources)
        print("Last message updated in repository")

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

    def set_chat_folder(self, chat_id: str, folder_id: str) -> bool:
        return self.repo.set_chat_folder(chat_id, folder_id)

    def get_chat_folder(self, chat_id: str) -> Optional[str]:
        return self.repo.get_chat_folder(chat_id)

    def remove_document_from_all_chats(self, doc_id: str) -> None:
        for chat in self.list_chats():
            if cid := chat.get("id"):
                self.repo.remove_document_from_chat(cid, doc_id)