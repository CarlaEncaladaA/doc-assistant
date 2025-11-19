"""
Chat Manager - Local JSON-based chat persistence
Compatible with the current architecture of the Document Assistant
"""

import json
import uuid
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional, Any

from .config import settings


class ChatManager:
    """Manages chat sessions stored in a local JSON file."""

    def __init__(self):
        self.storage_path: Path = settings.CACHE_DIR / "chats.json"
        self.chats: Dict[str, Any] = {}

        self._load()

    # ---------------------------
    # Internal helpers
    # ---------------------------
    def _load(self) -> None:
        """Load chat history from disk."""
        if self.storage_path.exists():
            try:
                with open(self.storage_path, "r", encoding="utf-8") as f:
                    self.chats = json.load(f)
            except Exception:
                self.chats = {}
        else:
            self.chats = {}

    def _save(self) -> None:
        """Save current chat history to disk."""
        try:
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump(self.chats, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"⚠️ Warning: Could not save chat data: {e}")

    def _now(self) -> str:
        return datetime.now().isoformat()

    # ---------------------------
    # Chat operations
    # ---------------------------
    def create_chat(self, title: str = "Nuevo chat") -> str:
        """Create a new chat session and return its ID."""
        chat_id = str(uuid.uuid4())

        self.chats[chat_id] = {
            "id": chat_id,
            "title": title,
            "created_at": self._now(),
            "updated_at": self._now(),
            "messages": [],
            "document_ids": []  # PDF IDs associated with this chat
        }

        self._save()
        return chat_id

    def list_chats(self) -> List[Dict[str, Any]]:
        """Return all chats sorted by last update."""
        return sorted(
            list(self.chats.values()),
            key=lambda c: c["updated_at"],
            reverse=True
        )

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        return self.chats.get(chat_id)

    def delete_chat(self, chat_id: str) -> bool:
        if chat_id in self.chats:
            del self.chats[chat_id]
            self._save()
            return True
        return False

    # ---------------------------
    # Messages
    # ---------------------------
    def add_message(self, chat_id: str, msg: Dict[str, Any]) -> None:
        """Add a message to a chat."""
        chat = self.chats.get(chat_id)
        if not chat:
            raise ValueError("Chat not found")

        chat["messages"].append({
            "type": msg.get("type", "user"),
            "text": msg.get("text", ""),
            "timestamp": self._now()
        })

        chat["updated_at"] = self._now()
        self._save()

    # ---------------------------
    # Document association
    # ---------------------------
    def add_document_to_chat(self, chat_id: str, doc_id: str) -> None:
        """Associate a processed PDF with a chat."""
        chat = self.chats.get(chat_id)
        if not chat:
            raise ValueError("Chat not found")

        if doc_id not in chat["document_ids"]:
            chat["document_ids"].append(doc_id)
            chat["updated_at"] = self._now()
            self._save()

    def get_documents_for_chat(self, chat_id: str) -> List[str]:
        """Return the list of PDF document IDs associated with a chat."""
        chat = self.chats.get(chat_id)
        if not chat:
            return []
        return chat["document_ids"]
    
    def remove_document_from_chat(self, chat_id: str, doc_id: str) -> bool:
        chat = self.chats.get(chat_id)
        if not chat:
            return False

        if doc_id in chat["document_ids"]:
            chat["document_ids"].remove(doc_id)
            self._save()
            return True

        return False
