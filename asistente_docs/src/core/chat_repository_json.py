# src/core/chat_repository_json.py
"""
Repositorio de chats local en JSON.
Se usa cuando settings.CHAT_STORAGE == "json".
"""

from .chat_repository import ChatRepository
import json
import uuid
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional, Any

from .config import settings


class _LocalJsonChatStorage:
    def __init__(self):
        self.storage_path: Path = settings.CACHE_DIR / "chats.json"
        self.chats: Dict[str, Any] = {}
        self._load()

    def _now(self) -> str:
        return datetime.now().isoformat()

    def _load(self):
        if self.storage_path.exists():
            try:
                with open(self.storage_path, "r", encoding="utf-8") as f:
                    self.chats = json.load(f) or {}
            except Exception:
                self.chats = {}
        else:
            self.chats = {}
            self._save()

    def _save(self):
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.storage_path, "w", encoding="utf-8") as f:
            json.dump(self.chats, f, indent=2, ensure_ascii=False)

    # ---------------- CRUD chats ----------------
    def create_chat(self, title: str = "Nuevo chat") -> str:
        chat_id = str(uuid.uuid4())
        now = self._now()
        self.chats[chat_id] = {
            "id": chat_id,
            "title": title,
            "created_at": now,
            "updated_at": now,
            "messages": [],
            "document_ids": [],
            "folder_path": None,
        }
        self._save()
        return chat_id

    def list_chats(self) -> List[Dict[str, Any]]:
        items = list(self.chats.values())
        return sorted(items, key=lambda x: x.get("updated_at", ""), reverse=True)

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        return self.chats.get(chat_id)

    def delete_chat(self, chat_id: str) -> bool:
        if chat_id in self.chats:
            del self.chats[chat_id]
            self._save()
            return True
        return False

    # ---------------- Messages ----------------
    def add_message(self, chat_id: str, msg: Dict[str, Any]) -> None:
        chat = self.chats.get(chat_id)
        if not chat:
            raise ValueError("Chat not found")
        chat["messages"].append(
            {
                "type": msg.get("type"),
                "text": msg.get("text", ""),
                "ts": msg.get("ts") or self._now(),
            }
        )
        chat["updated_at"] = self._now()
        self._save()

    # ---------------- Documents ----------------
    def add_document_to_chat(self, chat_id: str, doc_id: str) -> None:
        chat = self.chats.get(chat_id)
        if not chat:
            raise ValueError("Chat not found")
        if doc_id not in chat["document_ids"]:
            chat["document_ids"].append(doc_id)
            chat["updated_at"] = self._now()
            self._save()

    def get_documents_for_chat(self, chat_id: str) -> List[str]:
        chat = self.chats.get(chat_id)
        if not chat:
            return []
        return chat.get("document_ids", [])

    def remove_document_from_chat(self, chat_id: str, doc_id: str) -> bool:
        chat = self.chats.get(chat_id)
        if not chat:
            return False
        if doc_id in chat.get("document_ids", []):
            chat["document_ids"].remove(doc_id)
            chat["updated_at"] = self._now()
            self._save()
            return True
        return False

    # ---------------- Folder connection (fase futura) ----------------
    def set_chat_folder(self, chat_id: str, folder_path: str) -> bool:
        chat = self.chats.get(chat_id)
        if not chat:
            return False
        chat["folder_path"] = folder_path
        chat["updated_at"] = self._now()
        self._save()
        return True

    def get_chat_folder(self, chat_id: str) -> Optional[str]:
        chat = self.chats.get(chat_id)
        if not chat:
            return None
        return chat.get("folder_path")


class LocalJsonChatRepository(ChatRepository):
    def __init__(self):
        self.store = _LocalJsonChatStorage()

    def create_chat(self, title: str = "Nuevo chat") -> str:
        return self.store.create_chat(title)

    def list_chats(self) -> List[Dict[str, Any]]:
        return self.store.list_chats()

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        return self.store.get_chat(chat_id)

    def delete_chat(self, chat_id: str) -> bool:
        return self.store.delete_chat(chat_id)

    def add_message(self, chat_id: str, msg: Dict[str, Any]) -> None:
        return self.store.add_message(chat_id, msg)

    def add_document_to_chat(self, chat_id: str, doc_id: str) -> None:
        return self.store.add_document_to_chat(chat_id, doc_id)

    def get_documents_for_chat(self, chat_id: str) -> List[str]:
        return self.store.get_documents_for_chat(chat_id)

    def remove_document_from_chat(self, chat_id: str, doc_id: str) -> bool:
        return self.store.remove_document_from_chat(chat_id, doc_id)

    # fase futura
    def set_chat_folder(self, chat_id: str, folder_path: str) -> bool:
        return self.store.set_chat_folder(chat_id, folder_path)

    def get_chat_folder(self, chat_id: str) -> Optional[str]:
        return self.store.get_chat_folder(chat_id)