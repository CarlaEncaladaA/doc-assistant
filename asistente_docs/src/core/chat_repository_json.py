# src/core/chat_repository_json.py
"""
Repositorio de chats local en JSON.
Se usa cuando settings.CHAT_STORAGE == "json".

Este backend es útil para desarrollo o cuando no se quiere depender de MongoDB.
Guarda un archivo `chats.json` en la carpeta de caché configurada en settings.CACHE_DIR.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional, Any

from .config import settings
from .chat_repository import ChatRepository


class _LocalJsonChatStorage:
    def __init__(self) -> None:
        self.storage_path: Path = settings.CACHE_DIR / "chats.json"
        self.chats: Dict[str, Any] = {}
        self._load()

    # ------------------------------------------------------
    # Utilidades internas
    # ------------------------------------------------------
    def _now(self) -> str:
        return datetime.utcnow().isoformat()

    def _load(self) -> None:
        if self.storage_path.exists():
            try:
                with open(self.storage_path, "r", encoding="utf-8") as f:
                    data = json.load(f) or {}
                    if isinstance(data, dict):
                        self.chats = data
                    else:
                        self.chats = {}
            except Exception:
                self.chats = {}
        else:
            self.chats = {}
            self._save()

    def _save(self) -> None:
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.storage_path, "w", encoding="utf-8") as f:
            json.dump(self.chats, f, indent=2, ensure_ascii=False)

    # ------------------------------------------------------
    # CRUD de chats
    # ------------------------------------------------------
    def create_chat(self, title: str = "Nuevo chat") -> str:
        chat_id = str(uuid.uuid4())
        now = self._now()
        self.chats[chat_id] = {
            "id": chat_id,
            "title": title,
            "created_at": now,
            "updated_at": now,
            "last_used_at": now,
            # NUEVO: por defecto los chats recién creados son borradores
            # (no aparecen en el historial hasta la primera interacción)
            "is_draft": True,
            "messages": [],
            "documents": [],
            "document_ids": [],
            "folder_path": None,
        }
        self._save()
        return chat_id

    def list_chats(self) -> List[Dict[str, Any]]:
        # ✅ UX: NO listar chats borradores (is_draft=True)
        items = [c for c in self.chats.values() if c.get("is_draft") is not True]
        return sorted(
            items,
            key=lambda x: (x.get("last_used_at", ""), x.get("updated_at", "")),
            reverse=True,
        )

    def activate_chat(self, chat_id: str) -> None:
        chat = self.chats.get(chat_id)
        if not chat:
            return
        now = self._now()
        chat["is_draft"] = False
        chat["updated_at"] = now
        chat["last_used_at"] = now
        self._save()

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        return self.chats.get(chat_id)

    def delete_chat(self, chat_id: str) -> bool:
        if chat_id in self.chats:
            del self.chats[chat_id]
            self._save()
            return True
        return False

    def update_chat_title(self, chat_id: str, title: str) -> None:
        chat = self.chats.get(chat_id)
        if not chat:
            return
        chat["title"] = title
        now = self._now()
        chat["updated_at"] = now
        chat["last_used_at"] = now
        chat["is_draft"] = False
        self._save()

    # ------------------------------------------------------
    # Mensajes
    # ------------------------------------------------------
    def add_message(self, chat_id: str, msg: Dict[str, Any]) -> None:
        chat = self.chats.get(chat_id)
        if not chat:
            raise ValueError("Chat not found")

        messages = chat.setdefault("messages", [])
        messages.append(
            {
                "type": msg.get("type"),
                "text": msg.get("text", ""),
                "ts": msg.get("ts") or self._now(),
            }
        )
        now = self._now()
        chat["updated_at"] = now
        chat["last_used_at"] = now
        chat["is_draft"] = False
        self._save()

    # ------------------------------------------------------
    # Documentos
    # ------------------------------------------------------
    def _ensure_document_lists(self, chat: Dict[str, Any]) -> None:
        chat.setdefault("documents", [])
        chat.setdefault("document_ids", [])

    def add_document(self, chat_id: str, doc: Dict[str, Any]) -> None:
        chat = self.chats.get(chat_id)
        if not chat:
            raise ValueError("Chat not found")

        self._ensure_document_lists(chat)

        doc_id = doc.get("id")
        if doc_id and doc_id not in chat["document_ids"]:
            chat["document_ids"].append(doc_id)
        chat["documents"].append(doc)
        now = self._now()
        chat["updated_at"] = now
        chat["last_used_at"] = now
        chat["is_draft"] = False
        self._save()

    def add_document_to_chat(self, chat_id: str, doc_id: str) -> None:
        chat = self.chats.get(chat_id)
        if not chat:
            raise ValueError("Chat not found")

        self._ensure_document_lists(chat)

        if doc_id not in chat["document_ids"]:
            chat["document_ids"].append(doc_id)
            now = self._now()
            chat["updated_at"] = now
            chat["last_used_at"] = now
            chat["is_draft"] = False
            self._save()

    def get_documents_for_chat(self, chat_id: str) -> List[str]:
        chat = self.chats.get(chat_id)
        if not chat:
            return []

        self._ensure_document_lists(chat)
        return list(chat.get("document_ids", []))

    def remove_document_from_chat(self, chat_id: str, doc_id: str) -> bool:
        chat = self.chats.get(chat_id)
        if not chat:
            return False

        self._ensure_document_lists(chat)

        changed = False

        if doc_id in chat["document_ids"]:
            chat["document_ids"].remove(doc_id)
            changed = True

        before = len(chat["documents"])
        chat["documents"] = [d for d in chat["documents"] if d.get("id") != doc_id]
        if len(chat["documents"]) != before:
            changed = True

        if changed:
            chat["updated_at"] = self._now()
            self._save()

        return changed

    # ------------------------------------------------------
    # Carpeta asociada (fase futura)
    # ------------------------------------------------------
    def set_chat_folder(self, chat_id: str, folder_path: str) -> bool:
        chat = self.chats.get(chat_id)
        if not chat:
            return False
        chat["folder_path"] = folder_path
        now = self._now()
        chat["updated_at"] = now
        chat["last_used_at"] = now
        chat["is_draft"] = False
        self._save()
        return True

    def get_chat_folder(self, chat_id: str) -> Optional[str]:
        chat = self.chats.get(chat_id)
        if not chat:
            return None
        return chat.get("folder_path")


class ChatRepositoryJSON(ChatRepository):
    """
    Implementación concreta del ChatRepository usando almacenamiento local JSON.
    """

    def __init__(self) -> None:
        self.store = _LocalJsonChatStorage()

    # CRUD
    def create_chat(self, title: str = "Nuevo chat") -> str:
        return self.store.create_chat(title)

    def list_chats(self) -> List[Dict[str, Any]]:
        return self.store.list_chats()

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        return self.store.get_chat(chat_id)

    def delete_chat(self, chat_id: str) -> bool:
        return self.store.delete_chat(chat_id)

    def update_chat_title(self, chat_id: str, title: str) -> None:
        self.store.update_chat_title(chat_id, title)

    def activate_chat(self, chat_id: str) -> None:
        self.store.activate_chat(chat_id)

    # Mensajes
    def add_message(self, chat_id: str, msg: Dict[str, Any]) -> None:
        self.store.add_message(chat_id, msg)

    # Documentos
    def add_document(self, chat_id: str, doc: Dict[str, Any]) -> None:
        self.store.add_document(chat_id, doc)

    def add_document_to_chat(self, chat_id: str, doc_id: str) -> None:
        self.store.add_document_to_chat(chat_id, doc_id)

    def get_documents_for_chat(self, chat_id: str) -> List[str]:
        return self.store.get_documents_for_chat(chat_id)

    def remove_document_from_chat(self, chat_id: str, doc_id: str) -> bool:
        return self.store.remove_document_from_chat(chat_id, doc_id)

    # Carpeta asociada
    def set_chat_folder(self, chat_id: str, folder_path: str) -> bool:
        return self.store.set_chat_folder(chat_id, folder_path)

    def get_chat_folder(self, chat_id: str) -> Optional[str]:
        return self.store.get_chat_folder(chat_id)